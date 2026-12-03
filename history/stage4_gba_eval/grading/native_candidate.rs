//! STAGE IV ADDITION — not part of upstream gba-eval.
//!
//! Loads a candidate built as a *native* shared library (.so) exposing the same
//! ten `emu_*` C-ABI functions as the wasm ABI, and drives it through the same
//! `lockstep::Reference` trait the wasm loader implements. Scoring code is
//! untouched. Used only because this sandbox has no wasm32 Rust target.
//!
//! Differences from the upstream wasm path (documented, not hidden):
//!  * no fuel metering (a frame that would exhaust 5B wasm fuel is not trapped);
//!  * a candidate panic aborts the grader process instead of trapping one frame;
//!  * pointer width is 64-bit instead of 32-bit.
//! Each instance dlopen()s its own copy of the .so so emulator globals are not
//! shared between rayon workers.

use std::sync::atomic::{AtomicUsize, Ordering};

use anyhow::{bail, Context, Result};
use lockstep::{Reference, GBA_PIXELS};

static COUNTER: AtomicUsize = AtomicUsize::new(0);

type FnI = unsafe extern "C" fn() -> i32;
type FnP8 = unsafe extern "C" fn() -> *mut u8;
type FnLoad = unsafe extern "C" fn(i32) -> i32;
type FnKeys = unsafe extern "C" fn(u32);
type FnV = unsafe extern "C" fn();
type FnP32 = unsafe extern "C" fn() -> *const u32;
type FnP16 = unsafe extern "C" fn() -> *const i16;

pub struct NativeCandidate {
    label: String,
    _lib: libloading::Library,
    _path: std::path::PathBuf,
    f_rom_buffer: FnP8,
    f_load_rom: FnLoad,
    f_set_keys: FnKeys,
    f_run_frame: FnV,
    f_framebuffer: FnP32,
    f_audio_buffer: FnP16,
    f_audio_samples: FnI,
    audio_rate: u32,
    boot_frames: u32,
    fb_local: Box<[u32; GBA_PIXELS]>,
}

unsafe impl Send for NativeCandidate {}

impl NativeCandidate {
    pub fn new(so_path: &std::path::Path, label: String) -> Result<Self> {
        let n = COUNTER.fetch_add(1, Ordering::SeqCst);
        let copy = std::env::temp_dir().join(format!("native_cand_{}_{}.so", std::process::id(), n));
        std::fs::copy(so_path, &copy).with_context(|| format!("copying {so_path:?}"))?;
        unsafe {
            let lib = libloading::Library::new(&copy).context("dlopen candidate")?;
            macro_rules! sym { ($t:ty, $n:literal) => { *lib.get::<$t>($n).with_context(|| String::from_utf8_lossy($n).to_string())? } }
            let f_init: FnI = sym!(FnI, b"emu_init");
            let f_rom_buffer: FnP8 = sym!(FnP8, b"emu_rom_buffer");
            let f_load_rom: FnLoad = sym!(FnLoad, b"emu_load_rom");
            let _f_reset: FnI = sym!(FnI, b"emu_reset");
            let f_set_keys: FnKeys = sym!(FnKeys, b"emu_set_keys");
            let f_run_frame: FnV = sym!(FnV, b"emu_run_frame");
            let f_framebuffer: FnP32 = sym!(FnP32, b"emu_framebuffer");
            let f_audio_buffer: FnP16 = sym!(FnP16, b"emu_audio_buffer");
            let f_audio_samples: FnI = sym!(FnI, b"emu_audio_samples");
            let f_audio_rate: FnI = sym!(FnI, b"emu_audio_rate");
            let f_boot: Option<FnI> = lib.get::<FnI>(b"emu_boot_frames").ok().map(|s| *s);
            if f_init() == 0 { bail!("emu_init returned 0"); }
            let audio_rate = { let r = f_audio_rate(); if r > 0 { r as u32 } else { 32768 } };
            let boot_frames = f_boot.map(|f| f().max(0) as u32).unwrap_or(0);
            Ok(Self { label, _lib: lib, _path: copy, f_rom_buffer, f_load_rom, f_set_keys,
                      f_run_frame, f_framebuffer, f_audio_buffer, f_audio_samples,
                      audio_rate, boot_frames, fb_local: Box::new([0u32; GBA_PIXELS]) })
        }
    }

    pub fn load_rom(&mut self, rom: &[u8]) -> Result<()> {
        if rom.len() > 32 * 1024 * 1024 { bail!("ROM too large"); }
        unsafe {
            let buf = (self.f_rom_buffer)();
            std::ptr::copy_nonoverlapping(rom.as_ptr(), buf, rom.len());
            if (self.f_load_rom)(rom.len() as i32) == 0 { bail!("emu_load_rom returned 0"); }
        }
        Ok(())
    }
}

impl Drop for NativeCandidate {
    fn drop(&mut self) { let _ = std::fs::remove_file(&self._path); }
}

impl Reference for NativeCandidate {
    fn name(&self) -> &str { &self.label }
    fn run_frame(&mut self) {
        unsafe {
            (self.f_run_frame)();
            let p = (self.f_framebuffer)();
            if !p.is_null() {
                std::ptr::copy_nonoverlapping(p, self.fb_local.as_mut_ptr(), GBA_PIXELS);
            }
        }
    }
    fn set_keys(&mut self, keys: u16) { unsafe { (self.f_set_keys)(keys as u32) } }
    fn framebuffer(&self) -> &[u32; GBA_PIXELS] { &self.fb_local }
    fn drain_audio(&mut self) -> Vec<i16> {
        unsafe {
            let pairs = (self.f_audio_samples)();
            if pairs <= 0 { return Vec::new(); }
            let p = (self.f_audio_buffer)();
            if p.is_null() { return Vec::new(); }
            std::slice::from_raw_parts(p, pairs as usize * 2).to_vec()
        }
    }
    fn audio_rate(&self) -> u32 { self.audio_rate }
    fn boot_frames(&self) -> u32 { self.boot_frames }
}
