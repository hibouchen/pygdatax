import silx.io.nxdata

from pygdatax.gui import DataView
from silx.gui import qt
from pygdatax.icons import getQIcon
from pygdatax.gui import NexusTreeWidget, DataView, CommandTreatmentWidget, FunctionListWidget
from pygdatax.gui.treatmenttable import ReductionPackageWidget
import os
from pygdatax.instruments import sans
import shutil
from nexusformat.nexus import NeXusError
from pygdatax import cansas
import configparser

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

    def on_context_menu(self,event):
        menu = qt.QMenu()
        # concatenat 1D file
        concatAction = qt.QAction(getQIcon('concat.ico'), 'concat')
        concatAction.triggered.connect(self._concat)
        # convert to txt file
        convertAction = qt.QAction(getQIcon('nxs2text.ico'), 'convert to .txt')
        # convertAction.triggered.connect(self._convert2txt)
        # copy file path to clipboard
        # getPathAction = qt.QAction(getQIcon('clipboard.ico'), 'copy file path')
        # getPathAction.triggered.connect(self._copyPath2clipboard)
        # duplicate file within the same folder
        duplicateAction = qt.QAction(getQIcon('duplicate-file.png'), 'duplicate file')
        duplicateAction.triggered.connect(self._duplicateFiles)
        # delete files
        removeFileAction = qt.QAction(getQIcon('trash.png'), 'delete file')
        removeFileAction.triggered.connect(self._deleteFiles)
        # rename file
        renameFileAction = qt.QAction('rename file')
        renameFileAction.triggered.connect(self._renameFile)

        menu.addAction(concatAction)
        menu.addAction(convertAction)
        # menu.addAction(getPathAction)
        menu.addAction(duplicateAction)
        menu.addAction(removeFileAction)
        menu.addAction(renameFileAction)
        action = menu.exec_(self.mapToGlobal(event))

    def get_directory(self):
        model = self.fileListView.model()
        path = model.rootPath()
        return path

    def _concat(self):
        concat_file, _ = qt.QFileDialog.getSaveFileName(self, "Save concatenated file", os.getcwd(), "All (*.*); Nexus (*.nxs)", options=qt.QFileDialog.DontUseNativeDialog)
        files = self.get_selected_files()
        if len(files) > 1:
                sans.concat(concat_file, *files)

    def _duplicateFiles(self):
        fileList = self.get_selected_files()
        for file in fileList:
            path, ext = os.path.splitext(file)
            path += '_0'
            shutil.copyfile(file, path + ext)
        self.filesSelectedChanged.emit(fileList)

    def _deleteFiles(self):
        fileList = self.get_selected_files()
        msg = qt.QMessageBox()
        msg.setIcon(qt.QMessageBox.Warning)
        msg.setText("Are you sure you want to delete these files ?")
        msg.setInformativeText('The deleted files cannot be retrieved')
        msg.setWindowTitle("warning")
        msg.setStandardButtons(qt.QMessageBox.Yes | qt.QMessageBox.No)
        ans = msg.exec_()
        if ans == qt.QMessageBox.No:
            return
        self.fileListView.clearSelection()
        # clear model before using the filess
        for file in fileList:
            os.remove(file)

    def _renameFile(self):
        fileList = self.get_selected_files()
        if len(fileList) > 0:
            file = fileList[0]
        else:
            return
        self.fileListView.clearSelection()
        basename = os.path.basename(file)
        dir = os.path.dirname(file)
        name, done = qt.QInputDialog.getText(self, 'Rename file', 'new file name:', qt.QLineEdit.Normal, basename)
        if not done:
            return
        new_file = os.path.join(dir, name)
        if os.path.exists(new_file):
            # warning dialog
            msg = qt.QMessageBox()
            msg.setIcon(qt.QMessageBox.Warning)
            msg.setText("Filename already exists do you want to ovewrite it ?")
            msg.setWindowTitle("warning")
            msg.setStandardButtons(qt.QMessageBox.Yes | qt.QMessageBox.No)
            ans = msg.exec_()
            if ans == qt.QMessageBox.No:
                return
            else:
                os.rename(file, new_file)
        else:
            os.rename(file, new_file)


class SansMainWindow(qt.QMainWindow):
    packageWindow = None
    fileConverter = None
    nDet = 1
    instrument = ""
    def __init__(self):
        super().__init__()
        self.settings = qt.QSettings("instrument_config.ini", qt.QSettings.IniFormat)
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

        # menubar
        self.build_menu()


        centralWidget = qt.QWidget()
        leftWidget = qt.QWidget()
        splitter = qt.QSplitter(qt.Qt.Horizontal)
        hlayout = qt.QHBoxLayout()
        vlayout = qt.QVBoxLayout()
        vlayout.addWidget(self.fileBrowser)
        vlayout.addWidget(self.nexusTree)
        leftWidget.setLayout(vlayout)
        splitter.addWidget(leftWidget)
        splitter.addWidget(self.plotWindow)
        splitter.setStretchFactor(1,1)
        hlayout.addWidget(splitter)

        # hlayout.addWidget(self.plotWindow)
        centralWidget.setLayout(hlayout)
        self.setCentralWidget(centralWidget)

        # connect signal
        self.fileBrowser.filesSelectedChanged.connect(self.on_fileChanged)
        self.nexusTree.selectedNodeChanged.connect(self.on_nxtree_clicked)
        # treatement run
        self.editor.runClicked.connect(self.run_function)
        self.functionListWidget.runFunction.connect(self.run_function)
        self.functionListWidget.stackFunction.connect(self.stack_fucntion)
        self.nexusTree.operationPerformed.connect(self.on_tree_operation)

        # context menu for data file handling
        self.fileBrowser.fileListView.setContextMenuPolicy(qt.Qt.CustomContextMenu)
        self.fileBrowser.fileListView.customContextMenuRequested.connect(self.onContext)


    def build_menu(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu('&File')
        instrument_menu = menubar.addMenu('&Instrument')
        tools_menu = menubar.addMenu('&Tools')
        help_menu = menubar.addMenu('&Help')

        file_menu.addAction('&Exit', self.destroy)
        # instrument
        default_instrument = self.settings.value("DEFAULT/instrument")
        group = qt.QActionGroup(instrument_menu)
        for key in [i for i in self.settings.childGroups() if i != "DEFAULT" ]:
            action = qt.QAction(key, parent=self)
            action.setCheckable(True)
            instrument_menu.addAction(action)
            group.addAction(action)
        group.setExclusive(True)
        group.triggered.connect(self.on_instrument_changed)
        # set default instrument
        for a in group.actions():
            if a.iconText() == default_instrument:
                a.setChecked(True)
                group.triggered.emit(a)


        convert2nxsAction = qt.QAction('Convert selected files in NXsas files', parent=self)
        convert2nxsAction.triggered.connect(self.convert2nxsas)
        tools_menu.addAction(convert2nxsAction)

        makePackageAction = qt.QAction("Make reduction package", parent=self)
        makePackageAction.triggered.connect(self.on_make_package)
        tools_menu.addAction(makePackageAction)

        tableTreatment = qt.QAction("Treat data table", parent=self)
        tableTreatment.triggered.connect(self.on_treat_table)
        tools_menu.addAction(tableTreatment)

    def on_instrument_changed(self, action):
        name = action.iconText()
        self.instrument = name
        self.settings.setValue("DEFAULT/instrument", name)
        self.setWindowTitle("pygdatax_" + name)
        self.fileConverter = eval("cansas."+self.settings.value(name+"/converter"))
        self.nDet = self.settings.value(name+"/nDet")

    def on_make_package(self):
        directory = self.fileBrowser.get_directory()
        if self.packageWindow is None:
            self.packageWindow = ReductionPackageWidget(nDet=int(self.settings.value(self.instrument+"/nDet")),
                                                        directory=directory,
                                                        extension=self.settings.value(self.instrument+"/file_extension"))
        self.packageWindow.show()

    def on_treat_table(self):
        # TODO : finish this and it shall be the first version !!!!!
        file, filter = qt.QFileDialog.getOpenFileName(self, caption="open data",
                                                      directory=self.fileBrowser.get_directory(),
                                                      filter="table (*.xlsx | *.ods);; All (*.*)",
                                                      options=qt.QFileDialog.DontUseNativeDialog)
        if file:
            sans.treat_table(file, prefix='', extension='')

    def convert2nxsas(self):
        fileList = self.fileBrowser.get_selected_files()
        for file in fileList:
            if not file.endswith('.nxs'):
                if os.path.exists(file.split('.')[0] + '.nxs'):
                    print("NXsas file %s already exist" % file)
                else:
                    sans.convert2nxsas(file)

    def on_fileChanged(self, fileList):
        extension = self.settings.value(self.instrument+'/file_extension')
        nexusList = [file for file in fileList if file.endswith('.nxs')]
        rawDataList = [file for file in fileList if file.endswith(extension)]
        if rawDataList != []:
            temp_name = os.path.join(os.path.dirname(rawDataList[0]), "tmp.nxs")
            try:
                root = self.fileConverter(rawDataList[0])
            except NeXusError:
                return

            try:
                root.save(temp_name, mode='w')
                root.close()
                self.plotWindow.displayNxs([temp_name])
                self.nexusTree.load_files([temp_name])
            except NeXusError:
                if os.path.exists(temp_name):
                    os.remove(temp_name)
                    root.save(temp_name, mode='w')
                    root.unlock()
            #     else:
            #         raise Exception("Could not convert %s to nexus file" % rawDataList[0])
            # except:
            #     return


        else:
            self.nexusTree.load_files(fileList)
            self.plotWindow.displayNxs(nexusList)

        tempfileList = []
        # self.nexusTree.load_files(fileList)
        # self.plotWindow.displayNxs(nexusList)

    def on_nxtree_clicked(self, nodes):

        self.plotWindow.displayNxTree(nodes)

    def on_tree_operation(self):
        selectedFiles = self.fileBrowser.get_selected_files()
        model = self.nexusTree.treeview.findHdf5TreeModel()
        self.fileBrowser.filesSelectedChanged.emit(selectedFiles)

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

    def onContext(self, event):
        selectedFiles = self.fileBrowser.get_selected_files()
        treemodel = self.nexusTree.treeview.findHdf5TreeModel()
        treemodel.clear()
        self.fileBrowser.on_context_menu(event)


if __name__ == '__main__':
    import sys
    os.environ['HDF5_USE_FILE_LOCKING'] = 'FALSE'
    app = qt.QApplication([])
    # window = DataFileBrowserWidget()
    window = SansMainWindow()
    # window.directoryLineEdit.setText('../../../example_data/PAXY')
    window.show()
    sys.exit(app.exec_())