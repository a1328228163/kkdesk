use std::{os::windows::process::CommandExt, path::Path, process::Command};

const WINDOWS_RUN: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";
const STARTUP_NAME: &str = "KK Remote Lite";

pub fn register(executable: &Path) {
    let Some(path) = executable.to_str() else { return };
    let Some(system_root) = std::env::var_os("SystemRoot") else { return };
    let reg = Path::new(&system_root).join("System32").join("reg.exe");
    let command_line = format!("\"{path}\"");
    let mut query = Command::new(&reg);
    query.creation_flags(0x0800_0000).args(["query", WINDOWS_RUN, "/v", STARTUP_NAME]);
    if query.output().is_ok_and(|output| output.status.success()) {
        return;
    }
    let _ = Command::new(reg)
        .creation_flags(0x0800_0000)
        .args(["add", WINDOWS_RUN, "/v", STARTUP_NAME, "/t", "REG_SZ", "/d", &command_line, "/f"])
        .output();
}
