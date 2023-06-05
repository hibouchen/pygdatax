from pygdatax.gui import DataView
from silx.gui import qt
from pygdatax.icons import getQIcon
from pygdatax.gui import NexusTreeWidget, DataView, CommandTreatmentWidget, FunctionListWidget
import os
from pygdatax.instruments import sans


class DataFileBrowserWidget(qt.QWidget):

    filesSelectedChanged = qt.pyqtSignal(list)
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        # settings
        self.settings = qt.QSettings()
        # directory picker
        self.directoryLineEdit = qt.QLineEdit(parent=self)
        self.directoryPickerButton = qt.QPushButton()
        self.directoryPickerButton.setIcon(getQIcon('directory.ico'))
        self.directoryPickerButton.setToolTip('open data directory')
        # self.parentDir
        # file listview
        self.fileListView = qt.QListView()
        model = qt.QFileSystemModel(parent=self)
        model.setReadOnly(False)
        model.setFilter(qt.QDir.Files|qt.QDir.AllDirs | qt.QDir.NoDot)
        model.setNameFilterDisables(False)
        self.fileListView.setModel(model)
        self.fileListView.setSelectionMode(qt.QAbstractItemView.ExtendedSelection)
        if self.settings.contains("directory"):
            self.directoryLineEdit.setText(self.settings.value("directory"))
            self.set_directory()
        else:
            model.setRootPath("")
            self.fileListView.setRootIndex(model.index(""))
        # self.fileListView.setContextMenuPolicy(qt.Qt.CustomContextMenu)
        # self.fileListView.customContextMenuRequested.connect(self.on_context_menu)

        # filter combobox
        self.filterComboBox = qt.QComboBox()
        self.filterComboBox.addItems(["All (*.*)", "Nexus (*.nxs)", "Paxy (*.32)", "HDF5 (*.hdf)","EDF files (*.edf)"])
        # layout
        hlayout = qt.QHBoxLayout()
        hlayout.addWidget(qt.QLabel('directory :'))
        hlayout.addWidget(self.directoryLineEdit)
        hlayout.addWidget(self.directoryPickerButton)

        vlayout = qt.QVBoxLayout()
        vlayout.addLayout(hlayout)
        vlayout.addWidget(self.fileListView)
        vlayout.addWidget(self.filterComboBox)
        # widget = qt.QWidget()
        self.setLayout(vlayout)
        # self.setCentralWidget(widget)
        # connect signals
        self.directoryLineEdit.textChanged.connect(self.set_directory)
        self.directoryPickerButton.clicked.connect(self.choose_directory)
        self.filterComboBox.currentIndexChanged.connect(self.on_change_filter)
        self.fileListView.selectionModel().selectionChanged.connect(self.on_selection_changed)
        self.fileListView.doubleClicked.connect(self.on_double_click)
        # TODO : connect refresh button

    def on_change_filter(self, index):
        filter = self.filterComboBox.itemText(index)
        filter = filter.split('(')[-1]
        filter = filter.split(')')[0]
        model = self.fileListView.model()
        if filter == '*.*':
            model.setNameFilters([])
        else:
            model.setNameFilters([filter])
    def set_directory(self):
        text = self.directoryLineEdit.text()
        if os.path.exists(text):
            model = self.fileListView.model()
            model.setRootPath(text)
            self.fileListView.setRootIndex(model.index(text))
            self.settings.setValue('directory',text)
            os.chdir(text)

    def get_selected_files(self):
        fileList = []
        model = self.fileListView.model()
        indexes = self.fileListView.selectedIndexes()
        # for i in index.indexes():
        for i in indexes:
            if not model.isDir(i):
                fileList.append(model.filePath(i))
        return fileList
    def choose_directory(self):
        basedir = os.path.expanduser("~")
        fname = qt.QFileDialog.getExistingDirectory(self, 'Select data directory', basedir,
                                                    options=qt.QFileDialog.DontUseNativeDialog)
        if fname:
            self.directoryLineEdit.setText(fname)

    def on_selection_changed(self, index):
        fileList = []
        model = self.fileListView.model()
        indexes = self.fileListView.selectedIndexes()
        # for i in index.indexes():
        for i in indexes:
            if not model.isDir(i):
                fileList.append(model.filePath(i))
        self.filesSelectedChanged.emit(fileList)


    def on_double_click(self,index):
        model = self.fileListView.model()
        if model.isDir(index):
            self.directoryLineEdit.setText(os.path.abspath(model.filePath(index)))
        print(model.isDir(index))

    def on_context_menu(self,event):
        pass
        # print('context')
        # menu = qt.QMenu()
        # emptyCellAction = qt.QAction(getQIcon('empty_cell.ico'), 'empty cell')
        # emptyCellAction.triggered.connect(self._set_empty_cell)
        # darkAction = qt.QAction(getQIcon('dark.ico'), 'dark')
        # darkAction.triggered.connect(self._set_dark)
        # emptyBeamAction = qt.QAction(getQIcon('beam.ico'), 'empty beam')
        # emptyBeamAction.triggered.connect(self._set_empty_beam)
        # # trashAction = qt.QAction(getQIcon('cross.ico'), 'trash')
        # # trashAction.triggered.connect(self._set_trash)
        # sampleAction = qt.QAction('sample')
        # sampleAction.triggered.connect(self._set_sample)
        # maskAction = qt.QAction(getQIcon('mask.ico'), 'mask')
        # maskAction.triggered.connect(self._set_mask)
        # # build menu
        # menu.addAction(darkAction)
        # menu.addAction(emptyCellAction)
        # menu.addAction(emptyBeamAction)
        # # menu.addAction(trashAction)
        # menu.addAction(sampleAction)
        # menu.addAction(maskAction)
        # action = menu.exec_(self.mapToGlobal(event))

#

class SansMainWindow(qt.QMainWindow):
    
    def __init__(self):
        super().__init__()
        self.fileBrowser = DataFileBrowserWidget()
        self.nexusTree = NexusTreeWidget()
        self.plotWindow = DataView()
        # treatment dock widget
        self.treatmentDock = qt.QDockWidget('treatment', self)
        # self.treatmentDock.setStyleSheet("border: 5px solid black")
        self.treatmentDock.setFeatures(qt.QDockWidget.DockWidgetFloatable |
                                       qt.QDockWidget.DockWidgetMovable)
        self.editor = CommandTreatmentWidget(self, module=sans)
        self.treatmentDock.setWidget(self.editor)
        self.treatmentDock.setFloating(False)
        # replace the addTabbedwidget metho of the plot window
        self.plotWindow._dockWidgets.append(self.treatmentDock)
        self.plotWindow.addDockWidget(qt.Qt.RightDockWidgetArea, self.treatmentDock)
        # Add function list widget
        self.functionListWidget = FunctionListWidget(parent=self, module=sans)
        self.functionListDock = qt.QDockWidget('functions', self)
        self.functionListDock.setFeatures(qt.QDockWidget.DockWidgetFloatable |
                                          qt.QDockWidget.DockWidgetMovable)
        self.functionListDock.setFloating(False)
        self.functionListDock.setWidget(self.functionListWidget)
        self.plotWindow._dockWidgets.append(self.functionListDock)
        self.plotWindow.tabifyDockWidget(self.treatmentDock, self.functionListDock)
        self.functionListDock.show()
        # self.treatmentDock.setAllowedAreas(qt.Qt.BottomDockWidgetArea)
        # self.addDockWidget(qt.Qt.RightDockWidgetArea, self.treatmentDock)
        self.treatmentDock.show()


        centralWidget = qt.QWidget()
        hlayout = qt.QHBoxLayout()
        vlayout = qt.QVBoxLayout()
        vlayout.addWidget(self.fileBrowser)
        vlayout.addWidget(self.nexusTree)
        hlayout.addLayout(vlayout)
        hlayout.addWidget(self.plotWindow)
        centralWidget.setLayout(hlayout)
        self.setCentralWidget(centralWidget)

        # connect signal
        self.fileBrowser.filesSelectedChanged.connect(self.on_fileChanged)
        self.nexusTree.selectedNodeChanged.connect(self.on_nxtree_clicked)
        # treatement run
        self.editor.runClicked.connect(self.run_function)
        self.functionListWidget.runFunction.connect(self.run_function)
        self.functionListWidget.stackFunction.connect(self.stack_fucntion)
    def on_fileChanged(self, fileList):
        nexusList = [file for file in fileList if file.endswith('.nxs')]
        self.nexusTree.load_files(fileList)
        self.plotWindow.displayNxs(fileList)

    def on_nxtree_clicked(self, nodes):
        self.plotWindow.displayNxTree(nodes)

    def run_function(self, cmdList):
        qt.QApplication.setOverrideCursor(qt.Qt.WaitCursor)
        if type(cmdList) is not list:
            cmdList = [cmdList]
        selectedFiles = self.fileBrowser.get_selected_files()
        model = self.nexusTree.treeview.findHdf5TreeModel()
        model.clear()
        for file in selectedFiles:
            for script in cmdList:
                for line in script.splitlines():
                    cmd = 'sans.' + line.replace('root', '\'' + file.replace('\\', '/') + '\'')
                    try:
                        eval(cmd)
                        # print(cmd)
                    except:
                        print('command : '+cmd+'not performed on:' + file)
            # model.insertFile(file)
        self.nexusTree.operationPerformed.emit()
        self.fileBrowser.filesSelectedChanged.emit(selectedFiles)
        qt.QApplication.restoreOverrideCursor()

    def stack_fucntion(self, cmd):
        self.editor.stack_command(cmd)


if __name__ == '__main__':
    import sys
    app = qt.QApplication([])
    # window = DataFileBrowserWidget()
    window = SansMainWindow()
    # window.directoryLineEdit.setText('../../../example_data/PAXY')
    window.show()
    sys.exit(app.exec_())