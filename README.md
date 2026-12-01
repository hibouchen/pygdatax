# PYGDATAX
Python libray for Small Angle Neutron (SANS) and X-ray (SAXS) scattering data treatment and visualization.
This package can be used for the following instruments : 
 - Xeuss 2.0 SAXS instrument
 - SANS_LLB instrument installed at the Paul Scherrer Institut (PSI)
 - Xeuss 2.0 in reflectivity mode
## Installation
`pygdatax` is currently distributed from its GitHub repository, not from PyPI.

For the graphical applications, install it with `pipx` and the `full` extra:

```
pipx install "pygdatax[full] @ git+https://github.com/achennev/pygdatax.git"
```

Alternatively, install it in an existing Python environment with `pip`:

```
pip install "pygdatax[full] @ git+https://github.com/achennev/pygdatax.git"
```

The `full` extra installs the graphical dependencies, including PyQt5 and qtawesome.

To install only the library dependencies, omit `[full]`.

## Upgrade Version
To install the latest revision from GitHub again, rerun the installation command with `--force`:

```
pipx install --force "pygdatax[full] @ git+https://github.com/achennev/pygdatax.git"
```
## Launch Graphical User Interface for Xeuss data treatment and visualization
To launch the GUI, run in you terminal (or conda prompt):
````
pygdatax_gui
````
This GUI can also be used to visualize nexus files from SANS_LLB.

![alt text](pygdatax_screenshot_2.png)



## Run Graphical User Interface for scan log file visualization
From version 0.1.8, a new application  is available allowing to preview and fit the scan logfile of the Xeuss spectrometer

To launch it , run in your terminal the command:
````
pygdatax_log
````
![alt text](pygdatax_log_screenshot.png)

The two curves plotted per scans corresponds to the **roi0** (integration over the instrument's roi) signal and **ct0** signal (full detector sum)

To fit one curve, you can use the fit widget present within the toolbar. The fit will be performed on the current 
plot window which means that one can fit a speific part of the curve by zooming on it.

## Run Gaphical User Interface for X-Ray reflectivity treatment and visualzation
from version 2.0.0, a new application allows to treat and  vizualize X ray reflectiviy measurements performed on the Xeuss 2.0
apparatus. The command to run it is:
````
pygdatax_rx
````
