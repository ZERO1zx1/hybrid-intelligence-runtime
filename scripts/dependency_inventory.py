"""Build a CycloneDX inventory from the active pinned Rust and Python locks."""
import argparse
import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def component(ecosystem, name, version, checksums=None):
    key = f"pkg:{ecosystem}/{name}@{version}"
    item = {"type": "library", "bom-ref": key, "name": name, "version": version, "purl": key}
    if checksums:
        item["hashes"] = checksums
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    packages = tomllib.loads((ROOT / "Cargo.lock").read_text())["package"]
    components = []
    for package in packages:
        if package.get("source", "").startswith("registry+"):
            components.append(component("cargo", package["name"], package["version"],
                                        [{"alg": "SHA-256", "content": package["checksum"]}]))
    for line in (ROOT / "requirements.lock").read_text().splitlines():
        name, version = line.split("==", 1)
        components.append(component("pypi", name.lower(), version))
    ids = {item["bom-ref"] for item in components}
    if len(ids) != len(components):
        raise ValueError("duplicate dependency identity")
    document = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
                "metadata": {"component": {"type": "application", "name": "Hybrid Intelligence Runtime",
                                          "version": "0.1.0"}},
                "components": sorted(components, key=lambda item: item["bom-ref"])}
    args.output.write_text(json.dumps(document, indent=2) + "\n")
    print(json.dumps({"rust": len(components) - len((ROOT / "requirements.lock").read_text().splitlines()),
                      "python": len((ROOT / "requirements.lock").read_text().splitlines()),
                      "scope": "Rust and core Python locks; excludes model, training and system packages"}))


if __name__ == "__main__":
    main()
