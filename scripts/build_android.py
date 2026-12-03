"""Build and verify the Android companion with the installed Android SDK and JDK."""

import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
SDK = Path(
    os.getenv("ANDROID_HOME")
    or os.getenv("ANDROID_SDK_ROOT")
    or Path.home() / ("AppData/Local/Android/Sdk" if WIN else "Library/Android/sdk")
)


def latest(directory, prefix=""):
    return max(
        (
            p
            for p in directory.iterdir()
            if p.is_dir()
            and p.name.startswith(prefix)
            and all(part.isdecimal() for part in p.name.removeprefix(prefix).split("."))
        ),
        key=lambda p: tuple(map(int, p.name.removeprefix(prefix).split("."))),
    )


def build():
    tools = latest(SDK / "build-tools")
    platform = latest(SDK / "platforms", "android-") / "android.jar"
    suffix = ".exe" if WIN else ""
    java_bin = (
        Path(
            os.getenv("JAVA_HOME")
            or ("C:/Program Files/Android/Android Studio/jbr" if WIN else "/usr")
        )
        / "bin"
    )

    def j(name):
        return (
            str(java_bin / (name + suffix))
            if (java_bin / (name + suffix)).is_file()
            else name
        )

    def run(*args):
        subprocess.run(list(map(str, args)), check=True)

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        assets = tmp / "assets"
        shutil.copytree(ROOT / "android/assets", assets)
        for image_asset in ("agent-portrait-data.js", "avatar.js"):
            shutil.copy2(
                ROOT / "src/hermes_personal_agent/desktop" / image_asset, assets
            )
        apk = tmp / "unsigned.apk"
        resources = tmp / "resources.zip"
        run(
            tools / ("aapt2" + suffix),
            "compile",
            "--dir",
            ROOT / "android/res",
            "-o",
            resources,
        )
        run(
            tools / ("aapt2" + suffix),
            "link",
            resources,
            "-I",
            platform,
            "--manifest",
            ROOT / "android/AndroidManifest.xml",
            "-A",
            assets,
            "-o",
            apk,
        )
        classes = tmp / "classes"
        classes.mkdir()
        run(
            j("javac"),
            "--release",
            "8",
            "-encoding",
            "UTF-8",
            "-classpath",
            platform,
            "-d",
            classes,
            *sorted((ROOT / "android/src").rglob("*.java")),
        )
        jar = tmp / "classes.jar"
        with zipfile.ZipFile(jar, "w") as archive:
            for file in classes.rglob("*.class"):
                archive.write(file, file.relative_to(classes))
        run(
            j("java"),
            "-cp",
            tools / "lib/d8.jar",
            "com.android.tools.r8.D8",
            "--min-api",
            "26",
            "--lib",
            platform,
            "--output",
            tmp,
            jar,
        )
        with zipfile.ZipFile(apk, "a") as archive:
            archive.write(tmp / "classes.dex", "classes.dex")
        aligned = tmp / "aligned.apk"
        run(tools / ("zipalign" + suffix), "-f", "-p", "4", apk, aligned)
        keystore = os.getenv("AGENTOS_ANDROID_KEYSTORE")
        if keystore:
            alias = os.environ["AGENTOS_ANDROID_ALIAS"]
            password = "env:AGENTOS_ANDROID_STORE_PASSWORD"
        else:
            alias = "agentos-test"
            password = "pass:android"
            keystore = ROOT / ".state/android-test.jks"
            keystore.parent.mkdir(exist_ok=True)
            if not keystore.exists():
                run(
                    j("keytool"),
                    "-genkeypair",
                    "-alias",
                    alias,
                    "-keystore",
                    keystore,
                    "-keyalg",
                    "RSA",
                    "-keysize",
                    "3072",
                    "-validity",
                    "10000",
                    "-dname",
                    "CN=AgentOS Test",
                    "-storepass",
                    "android",
                    "-keypass",
                    "android",
                )
        signer = [j("java"), "-jar", tools / "lib/apksigner.jar"]
        output = tmp / "AgentOS-Android.apk"
        run(
            *signer,
            "sign",
            "--ks",
            keystore,
            "--ks-key-alias",
            alias,
            "--ks-pass",
            password,
            "--out",
            output,
            aligned,
        )
        run(*signer, "verify", "--verbose", output)
        shutil.copy2(output, dist / output.name)


if __name__ == "__main__":
    build()
