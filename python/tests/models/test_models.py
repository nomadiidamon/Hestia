import configparser
import os
import subprocess
import sys
from pathlib import Path

import pytest

import Hestia
from Hestia.models import (
    KNOWN_CATEGORIES,
    MODEL_DATABASE,
    ModelInfo,
    ModelCatalog,
    ModelCatalogEntry,
    ModelRecord,
    get_category,
    get_model_info,
    get_tier,
)
from Hestia.types import AcceleratorType, ModelSize


def test_enum_values():
    assert AcceleratorType("nvidia_cuda") is AcceleratorType.NVIDIA_CUDA
    assert [s.value for s in ModelSize] == ["tiny", "small", "medium", "large", "xlarge"]


def test_every_entry_has_required_keys():
    for tiers in MODEL_DATABASE.values():
        for entry in tiers.values():
            for key in (*KNOWN_CATEGORIES, "quantization", "batch_size", "context", "performance"):
                assert key in entry


@pytest.mark.parametrize("acc", list(MODEL_DATABASE))
@pytest.mark.parametrize("size", list(ModelSize))
def test_get_tier_always_resolves(acc, size):
    assert get_tier(acc, size)["models"]


def test_fallback_for_missing_tier():
    assert get_tier(AcceleratorType.INTEL_ONEAPI, ModelSize.XLARGE) == MODEL_DATABASE[
        AcceleratorType.INTEL_ONEAPI
    ][ModelSize.LARGE]


def test_unknown_accelerator_falls_back_to_cpu():
    entry = get_tier(AcceleratorType.QUALCOMM_HEXAGON, ModelSize.TINY)
    assert entry == MODEL_DATABASE[AcceleratorType.NONE][ModelSize.TINY]


def test_category_results_do_not_mutate_catalog():
    entry = get_tier(AcceleratorType.NONE, ModelSize.TINY)
    models = get_category(entry, "models")
    models.clear()
    assert get_category(entry, "models")
    entry["models"].clear()
    assert get_tier(AcceleratorType.NONE, ModelSize.TINY)["models"]


def test_model_info_reports_resolved_tier_and_accelerator():
    info = get_model_info(AcceleratorType.QUALCOMM_HEXAGON, ModelSize.TINY)
    assert info.accelerator is AcceleratorType.NONE
    assert info.size is ModelSize.TINY

    info = get_model_info(AcceleratorType.INTEL_ONEAPI, ModelSize.XLARGE)
    assert info.size is ModelSize.LARGE


def test_sparse_catalog_never_falls_upward_and_defaults_categories():
    model = ModelRecord("example:1b", "example", 1)
    entry = ModelCatalogEntry(AcceleratorType.NONE, ModelSize.MEDIUM, {"models": (model,)},
                              "q4_k_m", 1, 4096, "Slow")
    assert entry.categories["vision"] == ()
    with pytest.raises(LookupError):
        ModelCatalog([entry]).resolve(AcceleratorType.QUALCOMM_HEXAGON, ModelSize.TINY)
    with pytest.raises(ValueError, match="Duplicate"):
        ModelCatalog([entry, entry])


def test_get_category_unknown_is_empty():
    assert get_category(get_tier(AcceleratorType.NONE, ModelSize.TINY), "nope") == []


def test_get_model_info_single_and_all():
    info = get_model_info(AcceleratorType.NVIDIA_CUDA, ModelSize.SMALL)
    assert isinstance(info, ModelInfo)
    assert info.to_dict()["accelerator"] == "nvidia_cuda"
    assert info.get("tools")
    total = sum(len(t) for t in MODEL_DATABASE.values())
    assert len(get_model_info()) == total
    assert all(i.size is ModelSize.TINY for i in get_model_info(size=ModelSize.TINY))


def test_legacy_import_path():
    from Hestia.model_catalog import MODEL_DATABASE as legacy

    assert legacy is MODEL_DATABASE


def test_public_api():
    assert Hestia.get_model_info is get_model_info


def test_release_version_matches_shared_metadata_and_docs():
    root = Path(__file__).resolve().parents[3]
    metadata = configparser.ConfigParser()
    metadata.read(root / "project.ini", encoding="utf-8-sig")
    doxyfile = (root / "Doxyfile").read_text(encoding="utf-8")
    doxy_version = next(
        line.split("=", 1)[1].strip()
        for line in doxyfile.splitlines()
        if line.strip().startswith("PROJECT_NUMBER")
    )
    assert Hestia.__version__ == "0.6.0"
    assert metadata["project"]["version"] == Hestia.__version__
    assert doxy_version == Hestia.__version__


def test_models_does_not_import_hardware():
    code = "import sys, Hestia.models; assert not any(m.startswith('Hestia.hardware') for m in sys.modules)"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    subprocess.run([sys.executable, "-c", code], check=True, env=env)


def test_moe_model_name_parameter_estimates():
    mixtral = ModelRecord.from_name("mixtral:8x7b")
    assert mixtral.parameters_billions == 56.0

    qwen = ModelRecord.from_name("qwen3:30b-a3b")
    assert qwen.parameters_billions == 30.0
