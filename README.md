# VeriCold Log Plotter

VeriCold logfiles are created by Oxford Instruments plc. VeriCold Log Plotter is a viewer for them.

VeriCold Log Plotter is licensed under the [GNU LGPL version 3](https://www.gnu.org/copyleft/lesser.html).

### Requirements

- Python 3.10 or newer; the newer the better;
- `packaging` to handle Python packages;
- `numpy` to process the data;
- `pyqtgraph` to plot the data;

### Optional dependencies

- A Qt binding is required to run the graphical interface. Install one of the `pyside6`, `pyside2`, `pyqt5`, or `pyqt6` extras, for example `pip install 'vericold_plotter[pyside6]'`;
- `pyexcelerate` to export data into Office Open XML (aka XLSX) files; install it with `pip install 'vericold_plotter[xlsx]'`.

To install both a Qt binding and XLSX support, combine the extras, for example `pip install 'vericold_plotter[pyside6,xlsx]'`.
