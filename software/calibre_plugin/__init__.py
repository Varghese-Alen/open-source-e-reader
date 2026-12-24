"""Send to ER-1: a Calibre plugin that puts books on the ER-1 e-reader over Wi-Fi."""
from calibre.customize import InterfaceActionBase


class SendToER1(InterfaceActionBase):
    name = "Send to ER-1"
    description = "Sends the selected books to an ER-1 e-reader over Wi-Fi. Other formats are converted to EPUB first."
    supported_platforms = ["windows", "osx", "linux"]
    author = "Alen Mammen Varghese"
    version = (0, 1, 0)
    minimum_calibre_version = (6, 0, 0)
    actual_plugin = "calibre_plugins.er1.action:SendAction"
