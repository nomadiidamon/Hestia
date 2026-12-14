import sys

import pytest

from Hestia.hardware import _metal, gpu


@pytest.mark.skipif(sys.platform != "darwin", reason="requires the macOS Metal framework")
def test_native_metal_probe_on_macos():
    devices = _metal.metal_devices()
    if not devices:
        pytest.skip("no Metal devices available")
    for device in devices:
        assert device.name
        if device.name == "Apple M1":
            assert device.recommended_working_set_gb is not None
            assert device.recommended_working_set_gb > 0
            assert device.families is not None
            assert "Apple 7" in device.families
            assert device.registry_id is not None


@pytest.mark.skipif(sys.platform != "darwin", reason="requires macOS GPU detection")
def test_native_intel_6000_metal_detection():
    devices = [device for device in _metal.metal_devices()
               if device.name == "Intel(R) Iris(TM) Graphics 6000"]
    if len(devices) != 1:
        pytest.skip("requires Intel Iris Graphics 6000")
    gpus = [item for item in gpu._detect_apple() if item.name == "Intel HD Graphics 6000"]
    assert len(gpus) == 1
    assert gpus[0].metal_registry_id == devices[0].registry_id
    assert gpus[0].metal_gpu_families == devices[0].families
    assert gpus[0].metal_recommended_working_set_gb == devices[0].recommended_working_set_gb
