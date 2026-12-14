"""本地曲库的扫描、导入和删除。"""

import json
import math
import re
import shutil
import tempfile
from pathlib import Path


import sys
RES = Path(__file__).resolve().parent
HOME = Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else RES
SOURCE = HOME / "source"
SCORE_EXTENSIONS = {".txt", ".mid", ".midi", ".json"}
MODES_FILE = ".playback-modes.json"
METADATA_FILE = ".song-details.json"
def scan_library(folder):
    folder.mkdir(exist_ok=True)
    return sorted((path for path in folder.iterdir()
                   if path.name.casefold() not in (MODES_FILE, METADATA_FILE)
                   and path.suffix.lower() in SCORE_EXTENSIONS
                   and not path.is_symlink() and path.is_file()),
                  key=lambda path: path.name.casefold())


def validate_details(fields):
    if not isinstance(fields, dict) or set(fields) - {"title", "bpm", "meter"}:
        raise ValueError("曲目信息格式无效。")
    title, meter = fields.get("title", ""), fields.get("meter", "")
    if not isinstance(title, str) or "\n" in title or "\r" in title:
        raise ValueError("曲名应为单行文字。")
    if not isinstance(meter, str) or (meter and not re.fullmatch(r"[1-9]\d*/[1-9]\d*", meter)):
        raise ValueError("拍号格式应为 4/4、3/4 等。")
    bpm = fields.get("bpm")
    if "bpm" in fields and (type(bpm) not in (float, int) or not 0 < bpm < math.inf):
        raise ValueError("BPM 应为正数。")


def read_song_details(folder):
    try:
        data = json.loads((folder / METADATA_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("曲目信息文件格式无效。")
    for fields in data.values():
        validate_details(fields)
    return data


def set_song_details(path, folder, fields):
    validate_details(fields)
    details = read_song_details(folder)
    if fields:
        details[path.name] = fields
    else:
        details.pop(path.name, None)
    write_library_json(folder / METADATA_FILE, details)
    return details


def write_library_json(path, data):
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".library-", suffix=".tmp", delete=False) as file:
            temp_path = Path(file.name)
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def move_with_unique_name(path, directory, name):
    target = directory / name
    number = 1
    while True:
        if not target.exists() and not target.is_symlink():
            try:
                return path.rename(target)
            except FileExistsError:
                pass
        number += 1
        target = directory / f"{name.stem} ({number}){name.suffix}"


def import_song(path, folder):
    if path.suffix.lower() not in SCORE_EXTENSIONS or path.name.casefold() in (MODES_FILE, METADATA_FILE):
        raise ValueError("曲库支持 TXT、MIDI 和 JSON 曲谱。")
    name = Path(path.name)
    path = path.resolve(strict=True)
    folder.mkdir(exist_ok=True)
    if path.parent == folder.resolve() and path == (folder / name).resolve():
        return folder / path.name

    temp_path = None
    try:
        with path.open("rb") as source, tempfile.NamedTemporaryFile(dir=folder, delete=False) as draft:
            temp_path = Path(draft.name)
            shutil.copyfileobj(source, draft)
        return move_with_unique_name(temp_path, folder, name)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def remove_song(path, folder):
    if (path.parent != folder or path.suffix.lower() not in SCORE_EXTENSIONS
            or path.is_symlink() or not path.is_file()):
        raise ValueError("仅可删除曲库中的文件。")
    trash = folder / ".trash"
    trash.mkdir(exist_ok=True)
    if trash.resolve() != folder.resolve() / trash.name:
        raise OSError("曲库回收目录必须位于 source 内。")
    details = read_song_details(folder)
    removed = move_with_unique_name(path, trash, Path(path.name))
    if path.name in details:
        del details[path.name]
        try:
            write_library_json(folder / METADATA_FILE, details)
        except OSError:
            removed.rename(path)
            raise
    return removed
