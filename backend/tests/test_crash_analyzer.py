from __future__ import annotations

from app.services.crash_analyzer import CrashAnalyzer, decode_backtrace


def test_detect_brownout():
    analyzer = CrashAnalyzer()
    res = analyzer.analyze_line("Brownout detector was triggered")
    assert res["event"] is not None
    assert res["event"]["type"] == "brownout"
    assert res["event"]["severity"] == "critical"


def test_detect_guru_meditation_and_backtrace():
    analyzer = CrashAnalyzer()
    ev1 = analyzer.analyze_line(
        "Guru Meditation Error: Core  1 panic'ed (LoadProhibited). Exception was unhandled."
    )
    assert ev1["event"] is not None
    assert ev1["event"]["type"] == "guru_meditation"
    assert ev1["event"]["panic_reason"] == "LoadProhibited"

    ev2 = analyzer.analyze_line(
        "Backtrace: 0x400d1234:0x3ffb2210 0x400d1567:0x3ffb2230 0x400e0123:0x3ffb2250"
    )
    assert ev2["event"] is not None
    assert ev2["event"]["backtrace"] is not None
    assert ev2["event"]["decoded_backtrace"] is not None
    assert len(ev2["event"]["decoded_backtrace"]["raw_addresses"]) == 3


def test_detect_watchdog_and_upload_errors():
    analyzer = CrashAnalyzer()
    wdt = analyzer.analyze_line("E (10523) task_wdt: Task watchdog got triggered. The following tasks did not reset the watchdog in time:")
    assert wdt["event"] is not None
    assert wdt["event"]["type"] == "watchdog_timeout"

    upl = analyzer.analyze_line("A fatal error occurred: Failed to connect to ESP32: Timed out waiting for packet header")
    assert upl["event"] is not None
    assert upl["event"]["type"] == "upload_failed"

    perm = analyzer.analyze_line("serial.serialutil.SerialException: [Errno 13] could not open port /dev/ttyUSB0: [Errno 13] Permission denied: '/dev/ttyUSB0'")
    assert perm["event"] is not None
    assert perm["event"]["type"] == "port_access_error"


def test_detect_i2c_devices_and_adc_samples():
    analyzer = CrashAnalyzer()
    r1 = analyzer.analyze_line("I2C device found at address 0x3C !")
    r2 = analyzer.analyze_line("I2C device found at address 0x76 !")
    assert r1["i2c_device"]["address"] == "0x3C"
    assert "SSD1306" in r1["i2c_device"]["likely_device"]
    assert r2["i2c_device"]["address"] == "0x76"
    assert "BME280" in r2["i2c_device"]["likely_device"]
    assert len(analyzer.get_i2c_devices()) == 2

    adc = analyzer.analyze_line("ADC_SAMPLE=2048 mV=1650")
    assert adc["adc_sample"] is not None
    assert adc["adc_sample"]["raw"] == 2048
    assert adc["adc_sample"]["mv"] == 1650


def test_decode_backtrace_graceful_without_elf():
    res = decode_backtrace("0x400d1234:0x3ffb2210", elf_path="non_existent_file.elf")
    assert res["decoded"] is False
    assert res["raw_addresses"] == ["0x400d1234"]
