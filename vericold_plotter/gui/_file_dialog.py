import importlib.util
import os
from collections.abc import Callable, Collection, Iterable
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, TextIO, cast, final

import numpy as np
from numpy.typing import NDArray
from pyqtgraph.Qt import QtCore, QtWidgets

from ._settings import Settings

__all__ = ["FileDialog"]


class MimeType(NamedTuple):
    mimetypes: Collection[QtCore.QMimeType]
    saver: Callable[[str, NDArray[np.float64], Iterable[str], bool], None]


@final
class FileDialog(QtWidgets.QFileDialog):
    def __init__(self, settings: Settings, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent=parent)

        self.settings: Settings = settings

    def _join_file_dialog_formats(self, formats: dict[tuple[str, ...], str]) -> list[str]:
        def ensure_prefix(s: str, prefix: str) -> str:
            if s.startswith(prefix):
                return s
            return prefix + s

        f: tuple[str, ...]
        all_supported_extensions: list[str] = []
        for f in formats:
            all_supported_extensions.extend(ensure_prefix(_f, "*") for _f in f)
        format_lines: list[str] = [
            "".join(
                (
                    self.tr("All supported", "file type"),
                    "(",
                    " ".join(ensure_prefix(_f, "*") for _f in all_supported_extensions),
                    ")",
                )
            )
        ]
        n: str
        for f, n in formats.items():
            format_lines.append("".join((n, "(", " ".join(ensure_prefix(_f, "*") for _f in f), ")")))
        format_lines.append(self.tr("All files", "file type") + "(* *.*)")
        return format_lines

    def _save_csv(
        self,
        filename: str,
        data: NDArray[np.float64],
        header: Iterable[str],
        timestamps_as_iso: bool | None = None,
    ) -> None:
        if data.ndim != 2:
            raise ValueError(f"Invalid data shape: {data.shape}")

        if timestamps_as_iso is None:
            timestamps_as_iso = self.settings.export_timestamps_as_iso
        header = list(header)
        timestamp_columns: set[int] = {
            i for i, column_header in enumerate(header) if column_header.endswith(("(secs)", "(s)"))
        }

        f_out: TextIO
        with open(filename, "w", newline=self.settings.line_end) as f_out:
            f_out.write(self.settings.csv_separator.join(header) + "\n")
            for row in data.T:
                values: list[str] = []
                for i, value in enumerate(row):
                    if timestamps_as_iso and i in timestamp_columns:
                        try:
                            values.append(datetime.fromtimestamp(cast(float, value)).isoformat())
                        except (ValueError, OverflowError, OSError):
                            values.append("")
                    else:
                        values.append(f"{value}")
                f_out.write(self.settings.csv_separator.join(values) + "\n")

    def _save_xlsx(
        self,
        filename: str,
        data: NDArray[np.float64],
        header: Iterable[str],
        timestamps_as_iso: bool | None = None,
    ) -> None:
        try:
            from pyexcelerate import Font, Format, Panes, Style, Workbook, Worksheet
        except ImportError as ex:
            QtCore.qCritical(ex.msg)
            raise

        if data.ndim != 2:
            raise ValueError(f"Invalid data shape: {data.shape}")

        if timestamps_as_iso is None:
            timestamps_as_iso = self.settings.export_timestamps_as_iso
        header = list(header)

        workbook: Workbook = Workbook()
        worksheet: Worksheet.Worksheet = workbook.new_sheet(Path(self.settings.opened_file_name).stem)
        worksheet.panes = Panes(y=1)  # freeze first row

        header_style: Style = Style(font=Font(bold=True))
        datetime_style: Style = Style(format=Format("yyyy-mm-dd hh:mm:ss"), size=-1)
        auto_size_style: Style = Style(size=-1)

        col: int
        row: int
        for col in range(data.shape[0]):
            worksheet.set_cell_value(1, col + 1, header[col])
            if header[col].endswith(("(secs)", "(s)")):
                for row in range(data.shape[1]):
                    # `NaN`, overflow, or `localtime()` or `gmtime()` failure
                    with suppress(ValueError, OverflowError, OSError):
                        timestamp: datetime = datetime.fromtimestamp(cast(float, data[col, row]))
                        worksheet.set_cell_value(
                            row + 2,
                            col + 1,
                            timestamp.isoformat() if timestamps_as_iso else timestamp,
                        )
                    worksheet.set_cell_style(row + 2, col + 1, datetime_style)
            else:
                for row in range(data.shape[1]):
                    worksheet.set_cell_value(row + 2, col + 1, data[col, row])
                    worksheet.set_cell_style(row + 2, col + 1, auto_size_style)
        worksheet.set_row_style(1, header_style)
        workbook.save(filename)

    def get_open_filenames(self) -> list[str]:
        opened_filename: str = self.settings.opened_file_name

        supported_formats: dict[tuple[str, ...], str] = {
            ("*.vcl",): self.tr("VeriCold data logfile"),
        }

        self.restoreGeometry(self.settings.open_dialog_geometry)
        self.restoreState(self.settings.open_dialog_state)
        self.setAcceptMode(QtWidgets.QFileDialog.AcceptMode.AcceptOpen)
        self.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFiles)
        self.setNameFilters(self._join_file_dialog_formats(supported_formats))
        self.setOption(QtWidgets.QFileDialog.Option.HideNameFilterDetails, True)
        self.setWindowTitle(self.tr("Open"))
        if opened_filename:
            self.setDirectory(opened_filename)
            self.selectFile(opened_filename)

        if self.exec() and self.selectedFiles():
            self.settings.open_dialog_state = self.saveState()
            self.settings.open_dialog_geometry = self.saveGeometry()
            return self.selectedFiles()
        return []

    def export(
        self,
        data: NDArray[np.float64],
        header: Iterable[str],
        timestamps_as_iso: bool | None = None,
    ) -> None:
        if timestamps_as_iso is None:
            timestamps_as_iso = self.settings.export_timestamps_as_iso

        mime_db: QtCore.QMimeDatabase = QtCore.QMimeDatabase()

        exported_filename: str = self.settings.exported_file_name
        opened_filename: str = self.settings.opened_file_name

        supported_formats: list[MimeType] = [
            MimeType(mime_db.mimeTypesForFileName("*.csv"), self._save_csv),
        ]
        if importlib.util.find_spec("pyexcelerate") is not None:
            with suppress(KeyError):
                supported_formats.append(MimeType(mime_db.mimeTypesForFileName("*.xlsx"), self._save_xlsx))
        selected_format: MimeType | None = None
        if exported_filename:
            exported_file_mimetype: QtCore.QMimeType = mime_db.mimeTypeForName(exported_filename)
            if exported_file_mimetype.isValid():
                for supported_format in supported_formats:
                    if exported_file_mimetype in supported_format.mimetypes:
                        selected_format = supported_format
                        break
        elif supported_formats:
            selected_format = supported_formats[0]

        supported_mimetypes: list[QtCore.QMimeType] = []
        for supported_format in supported_formats:
            supported_mimetypes.extend(supported_format.mimetypes)

        self.restoreGeometry(self.settings.export_dialog_geometry)
        self.restoreState(self.settings.export_dialog_state)
        self.setAcceptMode(QtWidgets.QFileDialog.AcceptMode.AcceptSave)
        self.setMimeTypeFilters([t.name() for t in supported_mimetypes])
        self.setOption(QtWidgets.QFileDialog.Option.HideNameFilterDetails, True)
        self.setWindowTitle(self.tr("Export"))
        if exported_filename or opened_filename:
            self.setDirectory(str(Path(exported_filename or opened_filename).parent))
        if selected_format is not None:
            try:
                selected_mimetype: QtCore.QMimeType = next(iter(selected_format.mimetypes))
            except LookupError:
                pass
            else:
                self.selectMimeTypeFilter(selected_mimetype.name())
                self.selectFile(
                    str(
                        Path(exported_filename or opened_filename)
                        .with_name(Path(opened_filename).name)
                        .with_suffix(selected_mimetype.suffixes()[0])
                    )
                )

        if self.exec() and self.selectedFiles():
            self.settings.export_dialog_state = self.saveState()
            self.settings.export_dialog_geometry = self.saveGeometry()
            new_file_name: str = self.selectedFiles()[0]
            new_file_mimetype: QtCore.QMimeType = mime_db.mimeTypeForName(new_file_name)
            if (
                not new_file_mimetype.isValid() or new_file_mimetype not in supported_mimetypes
            ) and supported_mimetypes:
                new_file_mimetype = supported_mimetypes[0]

            # ensure the filename extension is correct
            if not new_file_mimetype.isValid():
                if supported_mimetypes:
                    new_file_mimetype = supported_mimetypes[0]
            else:
                new_file_mimetype_extensions: list[str] = new_file_mimetype.suffixes()
                if new_file_mimetype_extensions:
                    new_file_name_ext: str = Path(new_file_name).suffix
                    if new_file_name_ext.lstrip(os.extsep) not in new_file_mimetype_extensions:
                        new_file_name += os.extsep + new_file_mimetype_extensions[0]

            if not new_file_mimetype.isValid():
                QtWidgets.QMessageBox.warning(
                    self,
                    self.tr("Error"),
                    self.tr("Unknown file type:\n{0}").format(new_file_name),
                )
                return

            for supported_format in supported_formats:
                if new_file_mimetype in supported_format.mimetypes:
                    if (parent := self.parent()) is not None:
                        parent.setDisabled(True)
                        QtWidgets.QApplication.processEvents()
                    try:
                        supported_format.saver(new_file_name, data, header, timestamps_as_iso)
                    finally:
                        if parent is not None:
                            parent.setEnabled(True)
                    self.settings.exported_file_name = new_file_name
                    break

            # we should never reach to here
            if not new_file_mimetype.isValid():
                QtWidgets.QMessageBox.warning(
                    self,
                    self.tr("Error"),
                    self.tr("Unsupported file type:\n{0}").format(new_file_name),
                )
