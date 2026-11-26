"""fizz core -- non-UI logic for VCS protecting, RLskit packaging/FTP delivery,
and post-sim log analysis.

Kept free of any GUI toolkit import so it can be driven by the Qt frontend,
a future CLI, or tests alike. Long-running pieces (vcs/rlskit) take
an `on_line(text)` callback instead of writing to a widget directly -- the
caller decides whether that callback marshals back to a UI thread.
"""

import configparser
import datetime
import ftplib
import glob
import hashlib
import os
import re
import shutil
import subprocess
import time
from urllib.parse import unquote, urlparse

DEFAULT_VCS_OPTIONS = "-ipopt=partialprotect -ipopt=overwrite"
DEFAULT_FTP_URL = "ftp://share.srv/"
DEFAULT_VERSION = "V1P0"


# ---------------------------------------------------------------------------
# ~/.fizz.ini configuration
# ---------------------------------------------------------------------------

class FizzConfig:
    """Reads/writes ~/.fizz.ini: Preference, RLskitDefault, History and the
    per-directory RLskitHistoryTable."""

    def __init__(self, path=None):
        self.path = path or os.path.join(os.path.expanduser("~"), ".fizz.ini")

    def ensure_exists(self):
        if not os.path.isfile(self.path):
            self.create_default()

    def create_default(self):
        cfg = configparser.ConfigParser()
        cfg["Preference"] = {
            "vcs_key_file": "",
            "vcs_options": DEFAULT_VCS_OPTIONS,
        }
        cfg["RLskitDefault"] = {
            "ftp_url": DEFAULT_FTP_URL,
            "ftp_username": "",
            "ftp_password": "",
        }
        cfg["History"] = {
            "last_version": DEFAULT_VERSION,
            "last_timestamp": "",
        }
        with open(self.path, "w", encoding="utf-8") as f:
            cfg.write(f)

    def load(self):
        """Return a flat dict of preference/rlskit-default/history values."""
        self.ensure_exists()
        cfg = configparser.ConfigParser()
        cfg.read(self.path, encoding="utf-8")
        data = {
            "vcs_key_file": "",
            "vcs_options": DEFAULT_VCS_OPTIONS,
            "ftp_url": "",
            "ftp_username": "",
            "ftp_password": "",
            "last_version": "",
        }
        if cfg.has_section("Preference"):
            sec = cfg["Preference"]
            data["vcs_key_file"] = sec.get("vcs_key_file", "")
            data["vcs_options"] = sec.get("vcs_options", DEFAULT_VCS_OPTIONS)
        if cfg.has_section("RLskitDefault"):
            sec = cfg["RLskitDefault"]
            data["ftp_url"] = sec.get("ftp_url", "")
            data["ftp_username"] = sec.get("ftp_username", "")
            data["ftp_password"] = sec.get("ftp_password", "")
        if cfg.has_section("History"):
            data["last_version"] = cfg.get("History", "last_version", fallback="")
        return data

    def save(self, values):
        """values must provide: vcs_key_file, vcs_options, ftp_url,
        ftp_username, ftp_password, last_version."""
        cfg = configparser.ConfigParser()
        if os.path.isfile(self.path):
            cfg.read(self.path, encoding="utf-8")

        if not cfg.has_section("Preference"):
            cfg.add_section("Preference")
        cfg.set("Preference", "vcs_key_file", values.get("vcs_key_file", "").strip())
        cfg.set("Preference", "vcs_options", values.get("vcs_options", "").strip())

        if not cfg.has_section("RLskitDefault"):
            cfg.add_section("RLskitDefault")
        cfg.set("RLskitDefault", "ftp_url", values.get("ftp_url", "").strip())
        cfg.set("RLskitDefault", "ftp_username", values.get("ftp_username", "").strip())
        cfg.set("RLskitDefault", "ftp_password", values.get("ftp_password", ""))

        if not cfg.has_section("History"):
            cfg.add_section("History")
        cfg.set("History", "last_version", values.get("last_version", "").strip())
        cfg.set("History", "last_timestamp", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        with open(self.path, "w", encoding="utf-8") as f:
            cfg.write(f)

    @staticmethod
    def canonical_path(path):
        return os.path.normcase(os.path.normpath(os.path.abspath(path)))

    @classmethod
    def history_row_prefix(cls, src_path):
        abs_path = cls.canonical_path(src_path)
        key = hashlib.sha1(abs_path.encode("utf-8", errors="replace")).hexdigest()
        return f"row.{key}"

    def load_rlskit_for_dir(self, src_path):
        """Return dict(ftp_url, ftp_username, ftp_password, last_version) for
        this directory's history row, falling back to RLskitDefault, or None
        if there is no matching history row."""
        self.ensure_exists()
        cfg = configparser.ConfigParser()
        cfg.read(self.path, encoding="utf-8")

        result = {}
        if cfg.has_section("RLskitDefault"):
            sec = cfg["RLskitDefault"]
            result["ftp_url"] = sec.get("ftp_url", "")
            result["ftp_username"] = sec.get("ftp_username", "")
            result["ftp_password"] = sec.get("ftp_password", "")

        if cfg.has_section("RLskitHistoryTable"):
            prefix = self.history_row_prefix(src_path)
            row_path = cfg.get("RLskitHistoryTable", f"{prefix}.path", fallback="")
            if row_path and self.canonical_path(row_path) == self.canonical_path(src_path):
                result["ftp_url"] = cfg.get("RLskitHistoryTable", f"{prefix}.ftp_url", fallback=result.get("ftp_url", ""))
                result["ftp_username"] = cfg.get("RLskitHistoryTable", f"{prefix}.ftp_username", fallback=result.get("ftp_username", ""))
                result["ftp_password"] = cfg.get("RLskitHistoryTable", f"{prefix}.ftp_password", fallback=result.get("ftp_password", ""))
                last_ver = cfg.get("RLskitHistoryTable", f"{prefix}.last_version", fallback="")
                if last_ver:
                    result["last_version"] = last_ver
                return result
        return result or None

    def save_rlskit_upload_history(self, src_path, upload_file, ftp_target, version):
        if not src_path:
            return
        cfg = configparser.ConfigParser()
        if os.path.isfile(self.path):
            cfg.read(self.path, encoding="utf-8")
        if not cfg.has_section("RLskitHistoryTable"):
            cfg.add_section("RLskitHistoryTable")

        prefix = self.history_row_prefix(src_path)
        sec = "RLskitHistoryTable"
        cfg.set(sec, f"{prefix}.path", src_path)
        cfg.set(sec, f"{prefix}.last_version", version)
        cfg.set(sec, f"{prefix}.last_ftp_path", ftp_target)
        cfg.set(sec, f"{prefix}.last_upload_time", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        cfg.set(sec, f"{prefix}.last_upload_file", upload_file)

        with open(self.path, "w", encoding="utf-8") as f:
            cfg.write(f)

    def rlskit_history_rows(self):
        self.ensure_exists()
        cfg = configparser.ConfigParser()
        cfg.read(self.path, encoding="utf-8")

        rows = []
        if cfg.has_section("RLskitHistoryTable"):
            sec = cfg["RLskitHistoryTable"]
            prefixes = set()
            for key in sec.keys():
                if key.startswith("row.") and "." in key[4:]:
                    prefixes.add(key.rsplit(".", 1)[0])
            for prefix in sorted(prefixes):
                path = sec.get(f"{prefix}.path", "")
                if not path:
                    continue
                rows.append({
                    "prefix": prefix,
                    "path": path,
                    "version": sec.get(f"{prefix}.last_version", ""),
                    "ftp_path": sec.get(f"{prefix}.last_ftp_path", ""),
                    "upload_time": sec.get(f"{prefix}.last_upload_time", ""),
                    "upload_file": sec.get(f"{prefix}.last_upload_file", ""),
                })
        rows.sort(key=lambda r: r.get("upload_time", ""), reverse=True)
        return rows

    def delete_rlskit_history_rows(self, prefixes):
        if not prefixes:
            return
        self.ensure_exists()
        cfg = configparser.ConfigParser()
        cfg.read(self.path, encoding="utf-8")
        if not cfg.has_section("RLskitHistoryTable"):
            return

        all_keys = list(cfg["RLskitHistoryTable"].keys())
        for prefix in prefixes:
            for key in all_keys:
                if key.startswith(f"{prefix}."):
                    cfg.remove_option("RLskitHistoryTable", key)

        if cfg.has_section("RLskitHistoryTable") and not cfg.items("RLskitHistoryTable"):
            cfg.remove_section("RLskitHistoryTable")

        with open(self.path, "w", encoding="utf-8") as f:
            cfg.write(f)


# ---------------------------------------------------------------------------
# VCS Protect (streamed subprocess helper)
# ---------------------------------------------------------------------------

def run_vcs_protect(src_path, key_path, opts, on_line):
    """Run `vcs -ipprotect key_path <opts> src_path`, streaming combined
    stdout+stderr to on_line(text) line by line. Returns the return code."""
    cmd = ["vcs", "-ipprotect", key_path] + opts.split() + [src_path]
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        cwd=os.path.dirname(src_path) or ".",
    )
    if proc.stdout is not None:
        for line in proc.stdout:
            on_line(line)
    proc.wait()
    return proc.returncode


# ---------------------------------------------------------------------------
# RLskit: package, checksum, optional FTP upload
# ---------------------------------------------------------------------------

def full_suffix(version):
    """'V1P0' -> '_V1P0_R20260924' (today's date)."""
    version = (version or "").strip()
    if not version:
        return ""
    date_str = datetime.date.today().strftime("%Y%m%d")
    return f"_{version}_R{date_str}"


class RLskitResult:
    def __init__(self):
        self.dst_dir = ""
        self.tar_file = ""
        self.cksum = ""
        self.package_ok = False
        self.upload_ok = False
        self.upload_attempted = False
        self.upload_skipped = False
        self.target_url = ""


class RLskitCancelled(Exception):
    """Raised cooperatively when the user cancels packaging or uploading."""


class UploadCancelled(RLskitCancelled):
    """Raised cooperatively when the user cancels an active upload."""


def _terminate_process(proc):
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    except OSError:
        pass


def run_rlskit_ftp_upload(tar_file, target_url, ftp_user, ftp_pass, overwrite,
                          on_line, on_progress=lambda current, total: None,
                          should_cancel=lambda: False):
    """Upload one existing archive to FTP, optionally replacing its target."""
    result = RLskitResult()
    result.tar_file = tar_file
    result.target_url = target_url
    file_size = os.path.getsize(tar_file)
    parsed = urlparse(target_url)
    if parsed.scheme.lower() != "ftp":
        raise ValueError("覆盖上传目前只支持 FTP URL")

    if should_cancel():
        raise UploadCancelled("上传已取消")

    on_progress(0, file_size)
    ftp = ftplib.FTP()
    ftp.connect(parsed.hostname or "", parsed.port or 21, timeout=30)
    ftp.login(ftp_user, ftp_pass)
    try:
        if should_cancel():
            raise UploadCancelled("上传已取消")
        remote_path = unquote(parsed.path or "/")
        remote_dir, remote_name = remote_path.rsplit("/", 1)
        ftp.cwd(remote_dir or "/")
        try:
            entries = ftp.nlst()
        except ftplib.error_perm as e:
            # Some FTP servers (e.g. vsftpd/proftpd) return 550 for an empty dir.
            if str(e).startswith("550"):
                entries = []
            else:
                raise
        exists = any(os.path.basename(entry) == remote_name for entry in entries)
        if exists and not overwrite:
            result.upload_skipped = True
            on_line(
                f"=== 未上传: 远端文件已存在 ===\n"
                f"   {target_url}\n本地文件: {tar_file}\n\n"
            )
            return result
        if should_cancel():
            raise UploadCancelled("上传已取消")

        result.upload_attempted = True
        action = "覆盖上传" if exists else "FTP 上传"
        on_line(f"> {action}: {os.path.basename(tar_file)}\n   -> {target_url}\n")
        uploaded = 0
        temp_name = f".{remote_name}.fizz-uploading"
        backup_name = f".{remote_name}.fizz-backup"

        def _sent(block):
            nonlocal uploaded
            if should_cancel():
                raise UploadCancelled()
            uploaded += len(block)
            on_progress(min(uploaded, file_size), file_size)

        try:
            with open(tar_file, "rb") as upload_file:
                ftp.storbinary(
                    f"STOR {temp_name}", upload_file,
                    blocksize=256 * 1024, callback=_sent,
                )
            if should_cancel():
                raise UploadCancelled()
            if exists:
                try:
                    ftp.delete(backup_name)
                except ftplib.all_errors:
                    pass
                ftp.rename(remote_name, backup_name)
                try:
                    ftp.rename(temp_name, remote_name)
                except Exception:
                    ftp.rename(backup_name, remote_name)
                    raise
                try:
                    ftp.delete(backup_name)
                except ftplib.all_errors:
                    pass
            else:
                ftp.rename(temp_name, remote_name)
        except UploadCancelled:
            try:
                ftp.delete(temp_name)
            except ftplib.all_errors:
                pass
            on_line("\n--- 上传已取消，远端临时文件已清理 ---\n")
            raise
        except Exception:
            try:
                ftp.delete(temp_name)
            except ftplib.all_errors:
                pass
            raise
        result.upload_ok = True
        on_progress(file_size, file_size)
        on_line("\n--- FTP 上传完成 ---\n")
        return result
    finally:
        try:
            ftp.quit()
        except Exception:
            ftp.close()


def run_rlskit_package(src_dir, suffix, ftp_url, ftp_user, ftp_pass, on_line,
                       on_progress=lambda current, total: None,
                       should_cancel=lambda: False):
    """Copy src_dir -> src_dir+suffix, tar.gz it, cksum it, and optionally
    curl-upload it over FTP/HTTP if ftp_url+ftp_user are set and the remote
    file doesn't already exist. Returns an RLskitResult."""
    result = RLskitResult()
    src_dir = os.path.normpath(os.path.abspath(src_dir))
    if not suffix:
        raise ValueError("版本号后缀不能为空")
    parent = os.path.dirname(src_dir)
    src_name = os.path.basename(src_dir)
    dst_dir = os.path.join(parent, src_name + suffix)
    if os.path.abspath(dst_dir) == src_dir:
        raise ValueError("目标目录不能与源目录相同")
    tar_file = dst_dir + ".tar.gz"
    result.dst_dir = dst_dir
    result.tar_file = tar_file

    if should_cancel():
        raise RLskitCancelled("打包已取消")

    on_line(f"> 复制目录: {src_dir}\n   -> {dst_dir}\n")
    if os.path.exists(dst_dir):
        on_line("  [清理] 已存在的目标目录\n")
        shutil.rmtree(dst_dir)

    def _copy_file(src, dst, *, follow_symlinks=True):
        if should_cancel():
            raise RLskitCancelled("打包已取消")
        return shutil.copy2(src, dst, follow_symlinks=follow_symlinks)

    try:
        shutil.copytree(src_dir, dst_dir, copy_function=_copy_file)
    except RLskitCancelled:
        shutil.rmtree(dst_dir, ignore_errors=True)
        on_line("\n--- 打包已取消，已清理未完成的目标目录 ---\n")
        raise
    on_line("  复制完成\n\n")

    if should_cancel():
        raise RLskitCancelled("打包已取消")

    on_line(f"> 压缩: {os.path.basename(dst_dir)} -> {os.path.basename(tar_file)}\n")
    proc = subprocess.Popen(
        ["tar", "-czf", tar_file, "-C", parent, os.path.basename(dst_dir)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    while True:
        try:
            out, _ = proc.communicate(timeout=0.1)
            if out:
                on_line(out)
            break
        except subprocess.TimeoutExpired:
            if should_cancel():
                _terminate_process(proc)
                if os.path.exists(tar_file):
                    try:
                        os.remove(tar_file)
                    except OSError:
                        pass
                on_line("\n--- 打包已取消，已清理未完成的压缩包 ---\n")
                raise RLskitCancelled("打包已取消")
    if proc.returncode != 0:
        on_line(f"\n[错误] tar 退出码: {proc.returncode}\n")
        return result
    result.package_ok = True
    file_size = os.path.getsize(tar_file)
    on_line(f"  压缩完成: {file_size:,} bytes\n\n")

    if should_cancel():
        raise RLskitCancelled("打包已取消")

    on_line(f"> 计算 cksum: {os.path.basename(tar_file)}\n")
    proc = subprocess.Popen(
        ["cksum", tar_file], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    out, _ = proc.communicate()
    result.cksum = (out or "").strip()
    on_line(f"  {result.cksum}\n\n")

    if ftp_url and ftp_user:
        target_url = ftp_url.rstrip("/") + "/" + os.path.basename(tar_file)
        result.target_url = target_url
        on_line(f"> 检查远端文件: {os.path.basename(tar_file)}\n")
        parsed = urlparse(target_url)
        if parsed.scheme.lower() == "ftp":
            upload_result = run_rlskit_ftp_upload(
                tar_file, target_url, ftp_user, ftp_pass, False,
                on_line, on_progress, should_cancel,
            )
            result.upload_ok = upload_result.upload_ok
            result.upload_attempted = upload_result.upload_attempted
            result.upload_skipped = upload_result.upload_skipped
        else:
            chk = subprocess.run(
                ["curl", "-sI", "--fail", target_url, "-u", f"{ftp_user}:{ftp_pass}"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if chk.returncode == 0:
                result.upload_skipped = True
                on_line(f"=== 未上传: 远端文件已存在 ===\n   {target_url}\n本地文件: {tar_file}\n\n")
            else:
                result.upload_attempted = True
                on_line("  远端文件不存在，开始上传。\n")
                on_line(f"> 上传: {os.path.basename(tar_file)}\n   -> {target_url}\n")
                on_progress(0, 0)
                proc = subprocess.Popen(
                    ["curl", "-sS", "-T", tar_file, "-u", f"{ftp_user}:{ftp_pass}", target_url],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                )
                while True:
                    try:
                        _, stderr = proc.communicate(timeout=0.1)
                        break
                    except subprocess.TimeoutExpired:
                        if should_cancel():
                            _terminate_process(proc)
                            on_line("\n--- 上传已取消 ---\n")
                            raise UploadCancelled("上传已取消")
                if stderr:
                    on_line(stderr.decode(errors="replace"))
                on_line(f"\n--- curl 退出码: {proc.returncode} ---\n")
                if proc.returncode == 0:
                    result.upload_ok = True
                    on_progress(file_size, file_size)
    else:
        on_line("=== 未上传: 未填写 FTP URL/用户 ===\n\n")

    on_line(f"\n=== 完成 ===\n最终文件: {tar_file}\n")
    return result


def release_note_path(rlskit_src_dir):
    if rlskit_src_dir and os.path.isdir(rlskit_src_dir):
        return os.path.join(rlskit_src_dir, "Release_Note.txt")
    return ""


def load_release_note(path):
    if path and os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return None


def save_release_note(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# ---------------------------------------------------------------------------
# FTP directory browsing
# ---------------------------------------------------------------------------

def parse_ftp_target(url):
    parsed = urlparse(url if url else DEFAULT_FTP_URL)
    host = parsed.hostname or "share.srv"
    path = parsed.path or "/"
    return host, path


def connect_ftp(host, user, passwd, timeout=10):
    ftp = ftplib.FTP()
    ftp.connect(host, timeout=timeout)
    ftp.login(user or "anonymous", passwd or "")
    return ftp


def list_ftp_dir(ftp, path):
    """cwd into path and return (pwd, sorted entries).
    Each entry is a dict(name, is_dir, size, mtime), directories first."""
    ftp.cwd(path)
    pwd = ftp.pwd()
    entries = []

    def _parse_line(line):
        parts = line.split(None, 8)
        if len(parts) < 9:
            return
        perms = parts[0]
        if not perms or perms[0] not in ("d", "-", "l"):
            return
        name = parts[8]
        if perms.startswith("l") and " -> " in name:
            name = name.split(" -> ", 1)[0]
        if name in (".", ".."):
            return
        is_dir = perms.startswith("d")
        try:
            size = int(parts[4])
        except ValueError:
            size = 0
        mtime = " ".join(parts[5:8])
        entries.append({
            "name": name,
            "is_dir": is_dir,
            "size": size,
            "mtime": mtime,
        })

    ftp.retrlines("LIST", _parse_line)
    entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    return pwd, entries


# ---------------------------------------------------------------------------
# Post-sim log analysis
# ---------------------------------------------------------------------------

def search_postsim_files(dir_path, pattern):
    search_path = os.path.join(dir_path, "**", pattern)
    return sorted(f for f in glob.iglob(search_path, recursive=True) if os.path.isfile(f))


class EmptyFileError(Exception):
    pass


class UnknownEncodingError(Exception):
    pass


def analyze_timing_violations(file_path):
    """Return a list of dict(instance, info, path, line_number) for each
    "Timing violation" line found in file_path."""
    if not os.path.isfile(file_path) or os.path.getsize(file_path) == 0:
        raise EmptyFileError(file_path)

    lines = None
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                lines = f.readlines()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    if lines is None:
        raise UnknownEncodingError(file_path)

    results = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "Timing violation" in line:
            path_m = re.search(r'["\']([^"\']+)["\']', line)
            path_val = path_m.group(1) if path_m else "未提取到"
            line_m = re.search(r'(\d+):', line)
            line_num = line_m.group(1) if line_m else ""
            inst_m = re.search(r'Timing violation in\s+(\w+(\.\w+)+)\b', line, re.IGNORECASE)
            inst = inst_m.group(1) if inst_m else "未提取到"
            info = lines[i + 1].strip() if i + 1 < len(lines) else "无后续内容"
            results.append({
                "instance": inst, "info": info,
                "path": path_val, "line_number": line_num,
            })
            i += 1
        i += 1

    return results


def write_waive_instances(instances, lst_path="notimingcheck.lst"):
    with open(lst_path, "a", encoding="utf-8") as f:
        for inst in instances:
            f.write(f"instance {{{inst}}} {{noTiming}}\n")
