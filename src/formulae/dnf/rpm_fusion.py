from utils import sh

from ..formula import Formula

PACKAGES = ("rpmfusion-free-release", "rpmfusion-nonfree-release")
URL = "https://mirrors.rpmfusion.org/{0}/fedora/rpmfusion-{0}-release-{1}.noarch.rpm"


class RpmFusion(Formula):
    """Both repositories, because the nonfree one needs the free one."""

    name = "rpm-fusion"

    def installed(self):
        return sh.ok("rpm", "-q", *PACKAGES)

    def install(self):
        fedora = sh.output("rpm", "-E", "%fedora").strip()
        sh.run("sudo", "dnf", "install", "-y", *[URL.format(kind, fedora) for kind in ("free", "nonfree")])

    def uninstall(self):
        sh.run("sudo", "rpm", "-e", *PACKAGES)
