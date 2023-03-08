from silx.gui import qt
from silx.gui.widgets.TableWidget import TableWidget, TableView
import os
from pygdatax.gui import FileBrowserWidget, DirectoryBrowserWidget, DataView
from pygdatax.instruments.sans import make_reduction_package, treat_normalization_package
from silx.gui.dialog.ImageFileDialog import ImageFileDialog
from silx.gui.dialog.DatasetDialog import DatasetDialog
import typing

class SpectraItemDelegate(qt.QItemDelegate):

    def __init__(self, directory=None, parent=None):
        super().__init__(parent=parent)
        self.directory = None
        if directory:
            if os.path.isdir(directory) and os.path.exists(directory):
                self.directory = directory

    def createEditor(self, parent: qt.QWidget, option: 'QStyleOptionViewItem', index: qt.QModelIndex) -> qt.QWidget:
        editor = qt.QLineEdit(parent)
        if self.directory and index.column() != 3:
            completerList = os.listdir(self.directory)
            completer = qt.QCompleter(completerList)
            editor.setCompleter(completer)
        # self.setFixedHeight(30)
        # self.setContextMenuPolicy(qt.Qt.CustomContextMenu)
        # self.customContextMenuRequested.connect(self.genersateMenu)
        return editor

    # def setEditorData(self, editor: qt.QWidget, index: QtCore.QModelIndex) -> None:


class SpectraTableModel(qt.QAbstractTableModel):

    def __init__(self, directory = None, vertical_header= None):
        super().__init__()
        self._directory = None
        self.set_directory(directory)
        self._headers = ['scatt', 'trans', 'trans_empty', 'tr value']
        self._vertical_header = vertical_header
        self._data = [["", "", "", -1]]
        if vertical_header:
            for i in range(len(vertical_header)-1):
                self.insertRow(-1)

    def rowCount(self, parent: qt.QModelIndex = ...) -> int:
        return len(self._data)

    def columnCount(self, parent: qt.QModelIndex = ...) -> int:
        return len(self._headers)

    def headerData(self, section: int, orientation: qt.Qt.Orientation, role: int = ...)-> typing.Any:
        if orientation == qt.Qt.Horizontal and role == qt.Qt.DisplayRole:
            return self._headers[section]
        if orientation == qt.Qt.Vertical and role == qt.Qt.DisplayRole:
            if self._vertical_header:
                return self._vertical_header[section]
            else:
                return f"{section + 1}"

    def data(self, index: qt.QModelIndex, role: int = ...) -> typing.Any:
        if index.isValid():
            if role == qt.Qt.DisplayRole or role == qt.Qt.EditRole:
                value = self._data[index.row()][index.column()]
                return str(value)

    def setData(self, index: qt.QModelIndex, value: typing.Any, role: int = ...) -> bool:
        if role ==qt. Qt.EditRole:
            col = index.column()
            if col == 3:
                try:
                    self._data[index.row()][index.column()] = float(value)
                    self.dataChanged.emit(index, index)
                    return True
                except ValueError:
                    return False
            else:
                if os.path.exists(os.path.join(self._directory,value)):
                    self._data[index.row()][index.column()] = value
                    self.dataChanged.emit(index, index)
                    return True
                else:
                    return False
        return False

    def flags(self, index: qt.QModelIndex) -> qt.Qt.ItemFlags:
        return qt.Qt.ItemIsSelectable | qt.Qt.ItemIsEnabled | qt.Qt.ItemIsEditable

    def insertRow(self, row, parent=qt.QModelIndex()):
        self.beginInsertRows(qt.QModelIndex(), row, row)
        self._data.insert(row, ["", "", "", -1])
        self.endInsertRows()
        return True

    def removeRow(self, row: int, parent: qt.QModelIndex = qt.QModelIndex()) -> bool:
        self.beginRemoveRows(qt.QModelIndex(), row, row)
        del self._data[row]
        self.endRemoveRows()
        return True

    def set_directory(self, directory):
        if directory:
            if os.path.isdir(directory) and os.path.exists(directory):
                self._directory = directory


class SpectraTabelView(qt.QTableView):
    show_data_clicked = qt.pyqtSignal(str)
    def __init__(self, directory=None):
        super().__init__()
        self.setContextMenuPolicy(qt.Qt.ActionsContextMenu)
        self.setModel(SpectraTableModel(directory=directory, vertical_header=None))
        self.setItemDelegate(SpectraItemDelegate(parent=self, directory=directory))
        # add actions
        browseAction = qt.QAction(self)
        browseAction.setText('browse file')
        browseAction.triggered.connect(self.browse_data)
        showAction = qt.QAction(self)
        showAction.setText('show data')
        showAction.triggered.connect(self.on_show_data)
        self.addAction(browseAction)
        self.addAction(showAction)

    def set_directory(self, path):
        if os.path.exists(path) and os.path.isdir(path):
            model = self.model()
            model.set_directory(path)
            delegate = self.itemDelegate()
            delegate.directory = path
            self.setItemDelegate(delegate)

    def browse_data(self):
        index = self.currentIndex()
        file, filter = qt.QFileDialog.getOpenFileName(self, caption="open data", directory=self.model()._directory, filter="Nexus File (*.nxs);; All (*.*)", options=qt.QFileDialog.DontUseNativeDialog)
        # if self.directory:
        #     dialog.setDirectory(self.directory)
        if file:
            ans = os.path.basename(file)
            model = self.model()
            model.setData(index,ans, role = qt.Qt.EditRole)
            self.setModel(model)

    def on_show_data(self):
        model = self.model()
        index = self.currentIndex()
        data = model.data(index, role = qt.Qt.DisplayRole)
        directory = model._directory
        if data:
            self.show_data_clicked.emit(os.path.join(directory, data))


# class NormalizationTable(SpectraTable):
#
#     def __init__(self, parent=None):
#         super(NormalizationTable, self).__init__(parent=parent)
#         self.setRowCount(4)
#         self.setVerticalHeaderLabels(['water', 'Cd/B4C', 'empty cell' , 'empty beam'])
#
#     # TODO: finish this function in order to feed the makerductionpackage fucntion
#     def get_files(self):
#         for i in range(self.rowCount()):
#             for j in self.columnCount():
#                 pass
#
#     # TODO: code the set_transmission function of the normalization table
#     def set_transmission(self, trList):
#         pass
#
#
# class SubstractionTable(SpectraTable):
#
#     def __init__(self, parent=None):
#         super(SubstractionTable, self).__init__(parent=parent)
#         self.setRowCount(3)
#         self.setVerticalHeaderLabels(['empty beam', 'Cd/B4C', 'empty cell'])
#
#
# class SampleTable(SpectraTable):
#
#     def __init__(self):
#         super(SampleTable, self).__init__()
#         self.setRowCount(1)
#         # self.setColumnCount()


class ReductionParametersWidget(qt.QWidget):
    """
    Tab widget allowing to store reduction parameters such as the beam center, the mask file and the binning.
    The nummber of tabs corresponds to the number of detector
    """

    def __init__(self, parent=None):
        super(ReductionParametersWidget, self).__init__(parent=parent)
        self.x0LineEdit = qt.QLineEdit(parent=self)
        self.x0LineEdit.setValidator(qt.QDoubleValidator())
        self.y0LineEdit = qt.QLineEdit(parent=self)
        self.y0LineEdit.setValidator(qt.QDoubleValidator())
        self.distanceLineEdit = qt .QLineEdit(parent=self)
        self.distanceLineEdit.setValidator(qt.QDoubleValidator())
        self.binsLineEdit = qt.QLineEdit(parent=self)
        self.binsLineEdit.setValidator(qt.QIntValidator())
        self.maskLineEdit = FileBrowserWidget(label='mask file:', directory="", extensions="All files (*.*)", parent=self)
        layout = qt.QFormLayout()
        layout.addRow('x0 (pixels) : ', self.x0LineEdit)
        layout.addRow('y0 (pixels) :', self.y0LineEdit)
        layout.addRow('distance (mm):', self.distanceLineEdit)
        layout.addRow('bins :', self.binsLineEdit)
        vlayout = qt.QVBoxLayout()
        vlayout.addLayout(layout)
        vlayout.addWidget(self.maskLineEdit)
        self.setLayout(vlayout)

    def get_parameters(self):
        """
        Return a dictinnonary with reduction parameters (beam center, binning, mask file)
        :return:
        """
        d = {}
        x0 = self.x0LineEdit.text()
        if x0 != '':
            d['x0'] = float(x0)
        else:
            d['x0'] = None

        y0 = self.y0LineEdit.text()
        if y0 != '':
            d['y0'] = float(x0)
        else:
            d['y0'] = None

        # bins = self.binsLineEdit.text()
        # if bins != '':
        #     d['bins'] = float(x0)
        # else:
        #     d['bins'] = None
        mask_file = self.maskLineEdit.get_file()
        if os.path.exists(mask_file):
            d['mask_file'] = mask_file
        else:
            d['mask_file'] = None
        return d


class ReductionParametersTabWidget(qt.QTabWidget):
    
    def __init__(self, nDet=1, parent=None):
        super(ReductionParametersTabWidget, self).__init__(parent=parent)
        for i in range(nDet):
            self.addTab(ReductionParametersWidget(parent=self), 'detector' + str(i))

    def get_parameters(self):
        d_all = {}
        nDet = self.count()
        d_all['x0'] = []
        d_all['y0'] = []
        d_all['mask_files'] = []
        for i in range(nDet):
            widget = self.widget(i)
            d = widget.get_parameters()
            d_all['x0'].append(d['x0'])
            d_all['y0'].append(d['y0'])
            d_all['mask_files'].append(d['mask_file'])
        print(d_all)
        return d_all


class ReductionPackageWidget(qt.QWidget):

    def __init__(self, parent=None, nDet=1, directory=None):
        super(ReductionPackageWidget, self).__init__(parent=parent)
        self.parameterTabWidget = ReductionParametersTabWidget(nDet=nDet)
        self.table = NormalizationTable(parent=self)
        self.directoryBrowser = DirectoryBrowserWidget(label='data directory:', parent=self)
        # self.directoryButton = qt.QPushButton(parent=self)
        # self.directoryButton.setIcon(getQIcon('directory.ico'))
        self.packageFileLineEdit = qt.QLineEdit(parent=self)
        self.saveButton = qt.QPushButton('Save', parent=self)
        self.quitButton = qt.QPushButton('Quit', parent=self)
        # layout
        layout = qt.QVBoxLayout()
        layout.addWidget(self.directoryBrowser)
        layout.addWidget(self.parameterTabWidget)
        layout.addWidget(self.table)
        # filename of the package to be saved
        hlayout0 = qt.QHBoxLayout()
        hlayout0.addWidget(qt.QLabel('Package file:'))
        hlayout0.addWidget(self.packageFileLineEdit)
        layout.addLayout(hlayout0)
        # buttons
        hlayout = qt.QHBoxLayout()
        hlayout.addWidget(self.saveButton)
        hlayout.addWidget(self.quitButton)
        layout.addLayout(hlayout)
        self.setLayout(layout)

        # connect signals
        self.quitButton.clicked.connect(self.on_quit)
        self.saveButton.clicked.connect(self.on_save)
        self.directoryBrowser.directoryChanged.connect(self.on_directoryChanged)
        self.table.show_data_clicked.connect(self.on_showData)
        # init directory
        if directory and os.path.isdir(directory):
            self.directoryBrowser.set_directory(directory)

    def on_directoryChanged(self, path):
        self.table.set_directory(path)

    def on_showData(self, filepath):
        # we don't use it for the moment because the default viewer could be use to plot raw data
        pass

    def on_save(self):
        directory = self.directoryBrowser.get_directory()
        fname = self.packageFileLineEdit.text()
        param_dict = self.parameterTabWidget.get_parameters()
        print(param_dict)
        # TODO finish this

    def on_quit(self):
        self.close()


if __name__ == '__main__':
    import sys

    app = qt.QApplication([])
    folder = "/home/achennev/python/pygdatax/example_data/PAXY"
    # w = ReductionPackageWidget(nDet=0, directory=folder)
    # w = ReductionParametersTabWidget(nDet=3)
    w = SpectraTabelView(directory=folder)
    # model = SpectraTableModel(directory=folder)
    # delegate = SpectraItemDelegate(parent=w, directory=folder)
    # w.setModel(model)
    # w.setItemDelegate(delegate)
    w.show()
    result = app.exec_()
    app.deleteLater()
    sys.exit(result)
    # dark_file: str = None, empty_cell_file: str = None, empty_beam_file: str = None,
    #                            water_file: str = None,
    #                            mask_files: Union[str, list]= None,
    #                            x0: Union[float, list] = None,
    #                            y0
