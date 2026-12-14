import ctypes
import json
import plistlib
from types import SimpleNamespace

import pytest

from Hestia.hardware import GPUInfo, HardwareDetector, HardwareProfile
from Hestia.hardware import detector as detector_module
from Hestia.hardware import gpu as gpu_module
from Hestia.hardware import _metal
from Hestia.types import AcceleratorType


def test_apple_probe_parses_shared_memory(monkeypatch):
    class Result:
        returncode = 0
        stdout = json.dumps({"SPDisplaysDataType": [{
            "sppci_model": "Apple GPU",
            "spdisplays_vram_shared": "8192 MB",
            "spdisplays_metal": "Metal 3",
        }]})

    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: Result())
    monkeypatch.setattr(_metal, "metal_devices", lambda: [])
    found = gpu_module._detect_apple()
    assert found[0].accelerator is AcceleratorType.APPLE_METAL
    assert found[0].total_memory_gb == 8.0
    assert found[0].free_memory_gb is None
    assert found[0].compute_capability is None
    assert found[0].driver_version is None
    assert found[0].pci_bus_id is None
    assert found[0].uuid is None
    assert found[0].pci_vendor_id is None
    assert found[0].pci_device_id is None
    assert found[0].pnp_device_id is None


def test_apple_probe_attaches_metal_details_by_unique_name(monkeypatch):
    displays = [
        {"sppci_model": "Apple M1"},
        {"sppci_model": "External GPU", "spdisplays_vram": "8 GB"},
    ]
    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout=json.dumps({"SPDisplaysDataType": displays}),
    ))
    monkeypatch.setattr(_metal, "metal_devices", lambda: [
        _metal.MetalDevice("External GPU", 4, ["Mac 2"], 99),
        _metal.MetalDevice("Apple M1", 10.5, ["Apple 7", "Mac 2"], 42),
    ])
    monkeypatch.setattr(gpu_module, "_detect_nvidia", lambda: [])
    monkeypatch.setattr(gpu_module, "_detect_amd", lambda: [])

    found = gpu_module.detect_gpus(system_name="Darwin")
    assert found[0].total_memory_gb == 0
    assert found[0].free_memory_gb is None
    assert found[0].compute_capability is None
    assert found[0].uuid is None
    assert found[0].metal_recommended_working_set_gb == 10.5
    assert found[0].metal_gpu_families == ["Apple 7", "Mac 2"]
    assert found[0].metal_registry_id == 42
    assert found[1].metal_registry_id == 99
    data = json.loads(json.dumps(HardwareProfile(gpus=found).to_dict()))["gpus"][0]
    assert data["metal_recommended_working_set_gb"] == 10.5
    assert data["metal_gpu_families"] == ["Apple 7", "Mac 2"]
    assert data["metal_registry_id"] == 42


def test_intel_mac_matches_profiler_and_metal_names(monkeypatch):
    display = {"sppci_model": "Intel HD Graphics 6000", "spdisplays_vram_shared": "1536 MB",
               "spdisplays_device-id": "0x1626", "spdisplays_vendor": "Intel"}
    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout=json.dumps({"SPDisplaysDataType": [display]}),
    ))
    monkeypatch.setattr(_metal, "metal_devices", lambda: [
        _metal.MetalDevice("Intel(R) Iris(TM) Graphics 6000", 1.5, ["Mac 1", "Common 2"], 42),
    ])

    found = gpu_module._detect_apple()
    assert found[0].metal_recommended_working_set_gb == 1.5
    assert found[0].metal_gpu_families == ["Mac 1", "Common 2"]
    assert found[0].metal_registry_id == 42
    assert found[0].pci_device_id == "0x1626"


def test_macos_registry_correlates_metal_and_pci_properties(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [{
        "sppci_model": "Profiler name", "spdisplays_device-id": "0x1626",
    }])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [{
        "device-id": b"\x26\x16\x00\x00", "vendor-id": b"\x86\x80\x00\x00",
        "pcidebug": "0:2:0", "IORegistryEntryChildren": [{
            "IORegistryEntryID": 42, "VRAM,totalMB": 1536,
        }],
    }])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [
        _metal.MetalDevice("Different name", 1.5, ["Mac 1"], 42),
    ])

    gpu = gpu_module._detect_apple()[0]
    assert gpu.accelerator is AcceleratorType.APPLE_METAL
    assert (gpu.pci_vendor_id, gpu.pci_device_id, gpu.pci_bus_id) == ("0x8086", "0x1626", "00:02.0")
    assert gpu.total_memory_gb == 1.5
    assert gpu.free_memory_gb is None
    assert gpu.metal_registry_id == 42
    assert gpu.metal_gpu_families == ["Mac 1"]


@pytest.mark.parametrize("display,expected", [
    ({"spdisplays_metal": "Metal 3"}, True),
    ({"spdisplays_metalfamily": "spdisplays_mtlgpufamilymac1"}, True),
    ({"spdisplays_metal": "Metal: Not Supported"}, False),
    ({"spdisplays_metal": "spdisplays_metal_unsupported"}, False),
    ({}, False),
])
def test_macos_display_requires_metal_evidence(monkeypatch, display, expected):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [{"sppci_model": "GPU", **display}])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [])
    gpu = gpu_module._detect_apple()[0]
    assert (gpu.accelerator is AcceleratorType.APPLE_METAL) is expected
    if "spdisplays_metalfamily" in display:
        assert gpu.metal_gpu_families == ["Mac 1"]


def test_macos_uses_metal_when_profiler_fails(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [_metal.MetalDevice("GPU", 2, ["Mac 1"], 42)])
    gpu = gpu_module._detect_apple()[0]
    assert gpu.name == "GPU"
    assert gpu.accelerator is AcceleratorType.APPLE_METAL
    assert gpu.total_memory_gb == 0
    assert gpu.metal_registry_id == 42


def test_macos_metal_fallback_uses_registry_properties(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [{
        "device-id": b"\x26\x16", "vendor-id": b"\x86\x80", "pcidebug": "0:2:0",
        "IORegistryEntryChildren": [{"IORegistryEntryID": 42, "VRAM,totalMB": 1536}],
    }])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [_metal.MetalDevice("GPU", 1.5, None, 42)])
    gpu = gpu_module._detect_apple()[0]
    assert (gpu.pci_vendor_id, gpu.pci_device_id, gpu.pci_bus_id) == ("0x8086", "0x1626", "00:02.0")
    assert gpu.total_memory_gb == 1.5


def test_macos_kernel_driver_version_requires_registry_match(monkeypatch):
    entry = {"IORegistryEntryChildren": [{
        "IORegistryEntryID": 42, "CFBundleIdentifierKernel": "com.apple.driver.Example",
    }]}
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="125 0 com.apple.driver.Example (18.0.8) UUID\n")

    monkeypatch.setattr(gpu_module.subprocess, "run", run)
    assert gpu_module._macos_driver_version(entry, 42) == "18.0.8"
    assert calls == [["kextstat", "-b", "com.apple.driver.Example"]]
    assert gpu_module._macos_driver_version(entry, 99) is None
    assert len(calls) == 1


def test_macos_kernel_driver_version_handles_probe_failure(monkeypatch):
    entry = {"IORegistryEntryID": 42, "CFBundleIdentifierKernel": "com.apple.driver.Example"}
    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=1, stdout="",
    ))
    assert gpu_module._macos_driver_version(entry, 42) is None


def test_macos_accelerator_registry_enriches_matching_gpu(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_accelerators", lambda: [{
        "IORegistryEntryID": 42, "VRAM,totalMB": 1536,
        "CFBundleIdentifierKernel": "com.apple.driver.Example",
    }])
    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout="125 0 com.apple.driver.Example (18.0.8) UUID\n",
    ))
    gpus = [GPUInfo(0, "GPU", AcceleratorType.APPLE_METAL, 0, None, metal_registry_id=42),
            GPUInfo(1, "Other", AcceleratorType.APPLE_METAL, 0, None, metal_registry_id=99)]
    found = gpu_module._attach_macos_accelerator_details(gpus)
    assert found[0].total_memory_gb == 1.5
    assert found[0].driver_version == "18.0.8"
    assert found[1] == gpus[1]


def test_macos_accelerator_registry_rejects_duplicate_ids(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_accelerators", lambda: [
        {"IORegistryEntryID": 42, "VRAM,totalMB": 1536},
    ])
    gpus = [GPUInfo(index, "GPU", AcceleratorType.APPLE_METAL, 0, None, metal_registry_id=42)
            for index in range(2)]
    assert gpu_module._attach_macos_accelerator_details(gpus) == gpus


def test_macos_registry_memory_rejects_conflicting_values():
    entry = {"IORegistryEntryChildren": [{"VRAM,totalMB": 1536}, {"VRAM,totalMB": 2048}]}
    assert gpu_module._macos_registry_memory(entry) == 0


def test_macos_duplicate_pci_ids_do_not_attach_ambiguous_details(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [
        {"sppci_model": "Display A", "spdisplays_device-id": "0x1626"},
        {"sppci_model": "Display B", "spdisplays_device-id": "0x1626"},
    ])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [
        {"device-id": b"\x26\x16", "vendor-id": b"\x86\x80", "IORegistryEntryID": 42},
    ])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [_metal.MetalDevice("Other", 2, ["Mac 1"], 42)])
    found = gpu_module._detect_apple()
    assert all(gpu.accelerator is AcceleratorType.NONE and gpu.pci_vendor_id is None for gpu in found)
    assert all(gpu.metal_registry_id is None for gpu in found)


def test_macos_registry_match_takes_precedence_over_name(monkeypatch):
    monkeypatch.setattr(gpu_module, "_macos_displays", lambda: [{
        "sppci_model": "GPU A", "spdisplays_device-id": "0x1626",
    }])
    monkeypatch.setattr(gpu_module, "_macos_pci_devices", lambda: [{
        "device-id": b"\x26\x16", "IORegistryEntryID": 42,
    }])
    monkeypatch.setattr(_metal, "metal_devices", lambda: [
        _metal.MetalDevice("GPU A", 3, ["Mac 2"], 99),
        _metal.MetalDevice("GPU B", 1.5, ["Mac 1"], 42),
    ])
    gpu = gpu_module._detect_apple()[0]
    assert gpu.metal_registry_id == 42
    assert gpu.metal_recommended_working_set_gb == 1.5


def test_macos_registry_plist_is_parsed(monkeypatch):
    data = [{"device-id": b"\x26\x16", "IORegistryEntryID": 42}]
    monkeypatch.setattr(gpu_module.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout=plistlib.dumps(data),
    ))
    assert gpu_module._macos_pci_devices() == data


def test_metal_working_set_does_not_change_model_memory(monkeypatch):
    gpu = GPUInfo(0, "Apple M1", AcceleratorType.APPLE_METAL, 0, None,
                  metal_recommended_working_set_gb=2)
    monkeypatch.setattr(detector_module.memory, "detect_memory",
                        lambda: {"total_gb": 16, "available_gb": 10})
    monkeypatch.setattr(detector_module.gpu, "detect_gpus", lambda: [gpu])
    assert HardwareDetector().detect().available_for_models_gb == pytest.approx(7)


@pytest.mark.parametrize("names,metal_names", [
    (["Same", "Same"], ["Same"]),
    (["Same"], ["Same", "Same"]),
    (["Same"], ["Other"]),
])
def test_metal_details_require_unambiguous_name_match(names, metal_names):
    gpus = [GPUInfo(i, name, AcceleratorType.APPLE_METAL, 0, None)
            for i, name in enumerate(names)]
    devices = [_metal.MetalDevice(name, 5, ["Apple 7"], i)
               for i, name in enumerate(metal_names)]
    result = gpu_module._attach_metal_details(gpus, devices)
    assert result == gpus


def test_metal_probe_reads_available_properties_and_releases_objects(monkeypatch):
    class FakeAPI:
        objc = SimpleNamespace(objc_getClass=lambda name: 1)
        metal = SimpleNamespace(MTLCopyAllDevices=lambda: 3)

        def __init__(self):
            self.released = []

        def pointer(self, obj, name):
            return {(1, "alloc"): 2, (2, "init"): 4, (5, "name"): 6}[(obj, name)]

        def integer(self, obj, name):
            return {(3, "count"): 1, (5, "recommendedMaxWorkingSetSize"): 8 * 1024**3,
                    (5, "registryID"): 42}[(obj, name)]

        def indexed(self, obj, index):
            assert (obj, index) == (3, 0)
            return 5

        def string(self, obj):
            assert obj == 6
            return b"Apple M1"

        def responds(self, obj, name):
            return name in {"recommendedMaxWorkingSetSize", "registryID", "supportsFamily:"}

        def supports_family(self, obj, family):
            return family in {1001, 1007, 2002, 3003, 5001}

        def release(self, obj):
            self.released.append(obj)

    api = FakeAPI()
    monkeypatch.setattr(_metal, "_ObjC", lambda: api)
    assert _metal.metal_devices() == [
        _metal.MetalDevice("Apple M1", 8.0, ["Apple 7", "Mac 2", "Common 3", "Metal 3"], 42)
    ]
    assert api.released == [3, 4]


def test_metal_objc_bridge_reads_device_properties(monkeypatch):
    class Function:
        def __init__(self, func):
            self.func = func

        def __call__(self, *args):
            return self.func(*args)

    selectors = {}
    name = ctypes.create_string_buffer(b"Apple M1")
    released = []

    def selector(raw):
        decoded = raw.decode("ascii")
        for value, existing in selectors.items():
            if existing == decoded:
                return value
        value = len(selectors) + 10
        selectors[value] = decoded
        return value

    def dispatch(obj, sel, arg):
        method = selectors[sel]
        if method == "alloc":
            return 2
        if method == "init":
            return 3
        if method == "count":
            return 1
        if method == "objectAtIndex:":
            return 5
        if method == "name":
            return 6
        if method == "UTF8String":
            return ctypes.addressof(name)
        if method == "respondsToSelector:":
            return 1
        if method == "recommendedMaxWorkingSetSize":
            return 8 * 1024**3
        if method == "registryID":
            return 0x123456789
        if method == "supportsFamily:":
            return int(arg in {1007, 2002, 3003, 5001})
        if method == "release":
            released.append(obj)
            return 0
        raise AssertionError(method)

    message_send = ctypes.CFUNCTYPE(
        ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint64
    )(dispatch)
    objc = SimpleNamespace(
        objc_getClass=Function(lambda raw: 1),
        sel_registerName=Function(selector),
        objc_msgSend=message_send,
    )
    metal = SimpleNamespace(MTLCopyAllDevices=Function(lambda: 4))
    monkeypatch.setattr(_metal.ctypes, "CDLL", lambda path: metal if path.endswith("/Metal") else objc)

    assert _metal.metal_devices() == [
        _metal.MetalDevice("Apple M1", 8.0, ["Apple 7", "Mac 2", "Common 3", "Metal 3"], 0x123456789)
    ]
    assert released == [4, 3]


def test_metal_probe_missing_selectors_remain_unknown(monkeypatch):
    class FakeAPI:
        objc = SimpleNamespace(objc_getClass=lambda name: 1)
        metal = SimpleNamespace(MTLCopyAllDevices=lambda: 3)

        def pointer(self, obj, name):
            return {(1, "alloc"): 2, (2, "init"): 4, (5, "name"): 6}[(obj, name)]

        def integer(self, obj, name):
            assert (obj, name) == (3, "count")
            return 1

        def indexed(self, obj, index):
            return 5

        def string(self, obj):
            return b"Apple M1"

        def responds(self, obj, name):
            return False

        def release(self, obj):
            pass

    monkeypatch.setattr(_metal, "_ObjC", FakeAPI)
    assert _metal.metal_devices() == [_metal.MetalDevice("Apple M1", None, None, None)]


def test_metal_probe_unavailable_runtime_is_logged(monkeypatch, caplog):
    def unavailable():
        raise OSError("missing Metal framework")

    monkeypatch.setattr(_metal, "_ObjC", unavailable)
    with caplog.at_level("DEBUG"):
        assert _metal.metal_devices() == []
    assert "missing Metal framework" in caplog.text


@pytest.mark.parametrize("value,expected", [("1536 MB", 1.5), ("8 GB", 8.0), ("bad", 0.0)])
def test_apple_memory_parser(value, expected):
    assert gpu_module._parse_memory(value) == expected
