from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import cast

import numpy as np
from pyqtgraph.Qt import QtCore

from vericold_plotter.gui._file_dialog import FileDialog
from vericold_plotter.gui._settings import Settings


def test_save_csv_timestamp_columns() -> None:
    data: np.ndarray = np.array(
        [
            [0.0, np.nan, 1e300],
            [1.5, 2.0, np.inf],
            [5.0, 6.0, 7.0],
        ],
    )
    header: list[str] = ["Start (sec)", "Elapsed (s)", "Metric (secs)"]

    for iso_timestamps in (False, True):
        with TemporaryDirectory() as temp_directory:
            settings: SimpleNamespace = SimpleNamespace(
                csv_separator=",",
                line_end="\n",
                export_timestamps_as_iso=iso_timestamps,
            )
            output: Path = Path(temp_directory) / "export.csv"
            FileDialog._save_csv(
                cast(FileDialog, cast(object, SimpleNamespace(settings=settings))),
                str(output),
                data,
                header,
            )

            lines: list[str] = output.read_text().splitlines()
            assert lines[0] == ",".join(header)
            if iso_timestamps:
                assert lines[1] == ",".join(
                    [datetime.fromtimestamp(0.0).isoformat(), datetime.fromtimestamp(1.5).isoformat(), "5.0"],
                )
                assert lines[2] == f",{datetime.fromtimestamp(2.0).isoformat()},6.0"
                assert lines[3] == ",,7.0"
            else:
                assert lines[1] == "0.0,1.5,5.0"
                assert lines[2] == "nan,2.0,6.0"
                assert lines[3] == "1e+300,inf,7.0"


def test_export_timestamps_as_iso_setting() -> None:
    with TemporaryDirectory() as temp_directory:
        settings_file: Path = Path(temp_directory) / "settings.ini"
        settings: Settings = Settings(str(settings_file), QtCore.QSettings.Format.IniFormat)

        assert settings.export_timestamps_as_iso is False
        settings.export_timestamps_as_iso = True
        settings.sync()

        settings = Settings(str(settings_file), QtCore.QSettings.Format.IniFormat)
        assert settings.export_timestamps_as_iso is True
        export_preferences = settings.dialog[settings.tr("Export")]
        iso_setting = export_preferences[settings.tr("Export timestamps as ISO strings")]
        assert isinstance(iso_setting, Settings.CheckBox)
        assert iso_setting.callback == "export_timestamps_as_iso"


if __name__ == "__main__":
    test_save_csv_timestamp_columns()
    test_export_timestamps_as_iso_setting()
