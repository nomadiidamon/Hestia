"""
Hardware discovery and profiling.

On macOS, graphics memory is reported from system_profiler or IORegistry when
available; integrated GPUs share it with system RAM. Free GPU memory remains
unknown. Metal support is verified using Metal or system_profiler. Metal's
recommended working set, GPU families and registry ID are separate fields,
not VRAM, CUDA compute capability or a UUID. Metal devices are matched using
IORegistry or an unambiguous name. The probe checks Apple families 1-10, Mac
families 1-2, Common families 1-3 and Metal families 3-4. PCI details and the
loaded kernel driver version are reported when the registry exposes them.

@todo Create a threaded object that continuously monitors various hardware metrics such as CPU, GPU, and memory usage.
@todo Create a threaded object that continuously updates the hardware profile with the latest metrics.
"""

from .detector import HardwareDetector, detect_hardware
from .profile import GPUInfo, HardwareProfile

__all__ = ["GPUInfo", "HardwareDetector", "HardwareProfile", "detect_hardware"]