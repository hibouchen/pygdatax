from silx.gui import qt
from silx.gui.plot.StackView import StackView, StackViewMainWindow
from pygdatax.icons import getQIcon
import os
from pathlib import Path
import fabio
from pygdatax import nxlib, gui
from pygdatax.instruments import xeussrx

def get_edf_rx_description(filepath):
    des = []
    if os.path.isfile(filepath):
        if filepath.endswith('.edf'):
            dataObj = fabio.open(filepath)
            try:
                des.append(os.path.basename(filepath))
                des.append(dataObj.header['Comment'])
                des.append(dataObj.header['om'])
                des.append(dataObj.header['count_time'])
            except KeyError:
                des.append(os.path.split(filepath[1]))
                des += 3 * ['']
    return des


class EdfRxFileTable(qt.QTableWidget):
    directory = ''
    file_extension = '.edf'
    fileSelectedChanged = qt.pyqtSignal(str)
    directBeamFile = None

    def __init__(self, parent=None):
        super(EdfRxFileTable, self).__init__(parent=parent)
        self.setColumnCount(4)
        self.setRowCount(4)
        self.setSelectionBehavior(qt.QAbstractItemView.SelectRows)
        self.setHorizontalHeaderLabels(['File', 'comment', 'om (deg))', 'counting time'])
        self.currentItemChanged.connect(self.on_selectionChanged)
        self.setContextMenuPolicy(qt.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.generateMenu)

    def setDirectory(self, directory):
        folderPath = Path(directory)
        if folderPath.is_dir():
            self.directory = folderPath
            self.refresh()

    def refresh(self):
        self.currentItemChanged.disconnect()
        if os.path.isdir(self.directory):
            l = os.listdir(self.directory)
            # l.sort()
            fileList = []
            for item in l:
                if os.path.splitext(item)[1] == self.file_extension:
                    fileList.append(item)
            # self.clearContents()
            self.setRowCount(len(fileList))
            for i, file in enumerate(fileList):
                description = get_edf_rx_description(os.path.join(self.directory, file))
                for j, des in enumerate(description):
                    item = qt.QTableWidgetItem(des)
                    item.setFlags(qt.Qt.ItemIsSelectable | qt.Qt.ItemIsEnabled)
                    self.setItem(i, j, item)
                # check of the file was current set to parametric file
                filepath = os.path.join(self.directory, file)
                if filepath == self.directBeamFile:
                    self.set_row_bkg(i, qt.QColor("red"))
                    self.item(i, 0).setIcon(getQIcon('beam.ico'))

        self.sortItems(0, qt.Qt.AscendingOrder)
        self.currentItemChanged.connect(self.on_selectionChanged)

    def on_selectionChanged(self):
        row = self.currentRow()
        file = self.item(row, 0).text()
        self.fileSelectedChanged.emit(os.path.join(self.directory, file))

    def generateMenu(self, event):
        current_item = self.itemAt(event)
        # current_item = self.selectedItems()
        menu = qt.QMenu()
        directBeamAction = qt.QAction(getQIcon('beam.ico'), 'direct beam')
        directBeamAction.triggered.connect(self._set_direct_beam)
        sampleAction = qt.QAction('sample')
        sampleAction.triggered.connect(self._set_sample)
        # maskAction = qt.QAction(getQIcon('mask.ico'), 'mask')
        # maskAction.triggered.connect(self._set_mask)
        # build menu
        menu.addAction(directBeamAction)
        menu.addAction(sampleAction)
        # menu.addAction(maskAction)
        action = menu.exec_(self.mapToGlobal(event))

    def set_row_bkg(self, row, color):
        for i in range(self.columnCount()):
            item = self.item(row, i)
            item.setBackground(color)

    def _set_sample(self):
        for current_item in self.selectedItems():
            if current_item is not None:
                row = current_item.row()
                ncol = self.columnCount()
                first_col_item = self.item(row, 0)
                file = first_col_item.text()
                self.set_row_bkg(row, qt.QColor("white"))
                first_col_item.setIcon(qt.QIcon())
                fullfile = os.path.join(self.directory, file)
                # remove double reference
                if fullfile == self.directBeamFile:
                    self.directBeamFile = None
                # elif fullfile == self.maskFile:
                #     self.maskFile = None

    def _set_direct_beam(self):
        current_item = self.currentItem()
        if current_item is not None:
            current_eb_item = self.findItems(os.path.basename(str(self.directBeamFile)), qt.Qt.MatchExactly)
            # remove the previous empty cell icons
            if current_eb_item:
                self.set_row_bkg(current_eb_item[0].row(), qt.QColor("white"))
                filepath = os.path.join(self.directory, current_eb_item[0].text())
            row = current_item.row()
            ncol = self.columnCount()
            first_col_item = self.item(row, 0)
            file = first_col_item.text()
            self.set_row_bkg(row, qt.QColor("red"))
            first_col_item.setIcon(getQIcon('beam.ico'))
            # remove double reference
            fullfile = os.path.join(self.directory, file)
            self.directBeamFile = fullfile
            # if fullfile == self.maskFile:
            #     self.maskFile = None

    def get_sample_files(self):
        sampleList = []
        nRow = self.rowCount()
        for i in range(nRow):
            first_col_item = self.item(i, 0)
            file = first_col_item.text()
            # remove double reference
            fullfile = os.path.join(self.directory, file)
            if fullfile != self.directBeamFile:
                sampleList.append(fullfile)
        return sampleList, self.directBeamFile


class EdfRxTreatmentWidget(qt.QWidget):
    edfSelectionChanged = qt.pyqtSignal(str)
    treatementClicked = qt.pyqtSignal()
    treatementPerformed = qt.pyqtSignal()

    def __init__(self, parent=None):
        super(EdfRxTreatmentWidget, self).__init__(parent=parent)
        # directory selector
        self.directoryLineEdit = qt.QLineEdit(parent=self)
        self.directoryPickerButton = qt.QPushButton()
        self.directoryPickerButton.setIcon(getQIcon('direcrtory.ico'))
        self.refreshButton = qt.QPushButton()
        self.refreshButton.setIcon(getQIcon('refresh.ico'))
        # file table
        self.table = EdfRxFileTable(parent=self)
        # beam center coordinates
        self.x0LineEdit = qt.QLineEdit()
        self.y0LineEdit = qt.QLineEdit()
        # sample to detector distance
        self.distanceLineEdit = qt.QLineEdit()
        # define the angular offset in deg
        self.offsetLineEdit = qt.QLineEdit('0')
        # roi dimension
        self.roiWidthLineEdit = qt.QLineEdit('20')
        self.roiWidthLineEdit.setValidator(qt.QIntValidator())
        self.roiHeightLineEdit = qt.QLineEdit('5')
        self.roiHeightLineEdit.setValidator(qt.QIntValidator())

        # button to treat data
        self.treatButton = qt.QPushButton('treat selected')
        self.treatButton.setIcon(getQIcon('gear.ico'))
        self.treatButton.setToolTip('Compute reflectivity spectra')
        # parameter form layout
        formLayout = qt.QFormLayout()
        formLayout.addRow('x0 (pixels):', self.x0LineEdit)
        formLayout.addRow('y0 (pixels):', self.y0LineEdit)
        formLayout.addRow('distance (mm):', self.distanceLineEdit)
        formLayout.addRow('offset (°) :', self.offsetLineEdit)
        formLayout.addRow('roi width (pixels):', self.roiWidthLineEdit)
        formLayout.addRow('roi height (pixels):', self.roiHeightLineEdit)
        # general layout
        hlayout = qt.QHBoxLayout()
        hlayout.addWidget(qt.QLabel('directory :'))
        hlayout.addWidget(self.directoryLineEdit)
        hlayout.addWidget(self.directoryPickerButton)
        hlayout.addWidget(self.refreshButton)
        vlayout = qt.QVBoxLayout()
        vlayout.addLayout(hlayout)
        vlayout.addLayout(formLayout)
        vlayout.addWidget(self.table)
        vlayout.addWidget(self.treatButton)
        self.setLayout(vlayout)
        # connect signals
        self.directoryLineEdit.textChanged.connect(self.set_directory)
        self.directoryPickerButton.clicked.connect(self.choose_directory)
        # self.table.fileSelectedChanged.connect(self.on_file_selected)
        self.treatButton.clicked.connect(self.treat)

    def treat(self):
        self.treatementClicked.emit()
        try:
            x0 = float(self.x0LineEdit.text())
        except ValueError:
            x0 = None
        try:
            y0 = float(self.y0LineEdit.text())
        except ValueError:
            y0 = None
        try:
            offset = float(self.offsetLineEdit.text())
        except ValueError:
            offset = 0
        try:
            distance = float(self.distanceLineEdit.text())
        except ValueError:
            distance = None
        try:
            roi_width = float(self.roiWidthLineEdit.text())
        except ValueError:
            roi_width = None
        try:
            roi_height = float(self.roiHeightLineEdit.text())
        except ValueError:
            roi_height = None

        fileList, directBeamFile = self.table.get_sample_files()
        outputFolder = os.path.abspath(os.path.join(self.table.directory, os.pardir))
        outputFilename = os.path.relpath(self.table.directory, start=outputFolder) + '.nxs'
        outputFullPath = os.path.join(outputFolder, outputFilename)
        nxlib.build_rxnexus_from_edf(fileList, directBeamFile, outputFullPath,
                                     offset=offset)
        xeussrx.set_center(outputFullPath, x0=x0, y0=y0)
        xeussrx.set_roi(outputFullPath, roi_width=roi_width, roi_height=roi_height)
        xeussrx.set_distance(outputFullPath, distance=distance)
        # offset is already set
        xeussrx.compute_ref(outputFullPath)

    def set_directory(self):
        text = self.directoryLineEdit.text()
        self.table.setDirectory(text)
        # if os.path.exists(text):
        #     os.chdir(text)

    def choose_directory(self):
        # if self.table.directory:
        #     if os.path.exists(self.table.directory):
        #         basedir = self.table.directory
        #     else:
        #         basedir = os.path.expanduser("~")
        # else:

        basedir = os.path.expanduser("~")
        # print(basedir)
        fname = qt.QFileDialog.getExistingDirectory(self, 'Select data directory', directory=basedir,
                                                    options=qt.QFileDialog.DontUseNativeDialog)
        if fname:
            self.directoryLineEdit.setText(fname)
            # self.edfTab.table.setDirectory(fname)
            # self.nxsTab.setDirectory(fname)

class XeussRxMainWindow(qt.QMainWindow):
    """
    This window show an example of use of a Hdf5TreeView.

    The tree is initialized with a list of filenames. A panel allow to play
    with internal property configuration of the widget, and a text screen
    allow to display events.
    """

    def __init__(self):
        super(XeussRxMainWindow, self).__init__()
        self.plotWindow = gui.DataView()
        self.edfWidget = EdfRxTreatmentWidget(parent=self)
        self.nxsWidget = gui.NexusFileTable(parent=self)



if __name__ == '__main__':
    import sys
    import pygdatax.gui
    from silx.math.fit import FitManager
    from silx.gui.fit import FitWidget
    import nexusformat.nexus as nx
    from silx.math.fit import FitManager, FitTheory, fittheories

    def linearfun(x, a, b):
        return a * x + b


    app = qt.QApplication([])
    w = EdfRxTreatmentWidget()
    w.show()
    result = app.exec_()
    app.deleteLater()
    sys.exit(result)