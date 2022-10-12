from silx.gui import qt
from silx.gui.widgets.TableWidget import TableWidget, TableView
import os
from pygdatax.gui import DataView
from pygdatax.icons import getQIcon


class SpectraTable(TableWidget):
    show_data_clicked = qt.pyqtSignal(str)

    def __init__(self, parent=None, extenstion='.nxs'):
        super(SpectraTable, self).__init__(parent=parent, cut=True, paste=True)
        self.directory = None
        self.extension = extenstion
        self.setRowCount(3)
        self.setColumnCount(3)
        action = qt.QAction(self)
        action.setText('show data')
        action.triggered.connect(self.show_data)
        self.addAction(action)
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(['scatt', 'trans', 'trans_empty', 'tr value'])
        # self.setHorizontalHeaderLabels(['scatt', 'trans', 'tr value'])
        # self.setVerticalHeaderLabels(['empty beam', 'Cd/B4C', 'empty cell'])

    def set_directory(self, path):
        if os.path.exists(path) and os.path.isdir(path):
            self.directory = path

    def set_extension(self, ext):
        if '.' == ext[0]:
            self.extension = ext

    def show_data(self):
        if self.directory:
            self.show_data_clicked.emit(os.path.join(self.directory, self._text_last_cell_clicked))


class NormalizationTable(SpectraTable):

    def __init__(self, parent=None):
        super(NormalizationTable, self).__init__(parent=parent)
        self.setRowCount(4)
        self.setVerticalHeaderLabels(['empty beam', 'watter', 'Cd/B4C', 'empty cell'])


class SubstractionTable(SpectraTable):

    def __init__(self, parent=None):
        super(SubstractionTable, self).__init__(parent=parent)
        self.setRowCount(3)
        self.setVerticalHeaderLabels(['empty beam', 'Cd/B4C', 'empty cell'])


class SampleTable(SpectraTable):

    def __init__(self):
        super(SampleTable, self).__init__()
        self.setRowCount(1)
        # self.setColumnCount()


class ReductionPackageWidget(qt.QWidget):

    def __init__(self, parent=None):
        super(ReductionPackageWidget, self).__init__(parent=parent)
        self.table = NormalizationTable(parent=self)
        self.x0LineEdit = qt.QLineEdit(parent=self)
        self.y0LineEdit = qt.QLineEdit(parent=self)
        # self.directoryLineEdit = qt.QLineEdit(parent=self)
        # self.directoryButton = qt.QPushButton(parent=self)
        # self.directoryButton.setIcon(getQIcon('directory.ico'))
        self.makeFileLineEdit = qt.QLineEdit(parent=self)
        self.filenameLineEdit = qt.QLineEdit(parent=self)
        self.saveButton = qt.QPushButton('Save', parent=self)
        self.quitButton = qt.QPushButton('Quit', parent=self)
        # layout
        layout = qt.QVBoxLayout()
        flayout = qt.QFormLayout()
        flayout.addRow('x0 (pixels):', self.x0LineEdit)
        flayout.addRow('y0 (pixels):', self.y0LineEdit)
        self.setLayout(flayout)
        vlayout = qt.QVBoxLayout()


if __name__ == '__main__':
    import sys

    app = qt.QApplication([])
    w = SpectraTable()
    w.show()
    result = app.exec_()
    app.deleteLater()
    sys.exit(result)
