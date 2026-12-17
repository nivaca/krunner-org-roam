#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""Publica una versión de krunner-org-roam en GitHub (con gh): la etiqueta
vVERSIÓN (el Version del spec, packaging/krunner-org-roam.spec), firmada, con el RPM firmado y el ZIP del
código (krunner-org-roam-VERSIÓN.zip) adjuntos, cada uno con su firma
separada (ARCHIVO.asc), SHA256SUMS y su firma, y la clave pública que las
comprueba todas; y la compila en Copr.

Todo se firma con la clave del proyecto (SIGNING_KEY de
packaging/build-rpm.sh), y cada firma se comprueba con la clave pública
que se publica, antes de publicar nada.

    python3 tools/release.py [--redo] [--notes TEXT | --notes-file FILE]
                             [--no-build] [--no-tests] [--no-copr]
                             [--dry-run] [--yes]

En orden, cada paso solo si hace falta:

1. comprueba que el repositorio esté en main, sin nada por confirmar, que
   gh, gpg, rpmbuild y copr-cli estén instalados y que la clave de
   firma esté en gpg;
2. corre las pruebas, cada archivo en un proceso propio, a la vez
   (tools/test.py; salvo con --no-tests);
3. hace el RPM firmado en build/rpm/ (packaging/build-rpm.sh --sign, que
   comprueba su firma; gpg pide la frase de contraseña), salvo con
   --no-build (entonces se usa el que haya en build/rpm/), y el ZIP del
   código de HEAD (git archive, en build/release/, siempre); luego los firma
   (tools/sign_release.py: ARCHIVO.asc, build/release/SHA256SUMS y su .asc)
   y comprueba cada firma solo con la clave pública que se publica
   (packaging/RPM-GPG-KEY-krunner-org-roam);
4. manda el RPM de código a Copr (copr-cli build, proyecto
   nivaca/krunner-org-roam) y espera el resultado, salvo con --no-copr.
   Copr lo compila para cada Fedora del proyecto, corre otra vez las
   pruebas y lo firma con su propia clave; si falla, la versión se detiene
   aquí y nada llega a GitHub.  Cada compilación necesita una
   versión-revisión mayor que la anterior, así que el spec debe haberse
   subido antes (rpmdev-bumpspec, véase packaging/COPR.org);
5. pone en HEAD la etiqueta vVERSIÓN, firmada con la misma clave (git tag
   --sign), y la comprueba (git tag --verify).  Si la etiqueta ya está en
   otro commit, se detiene, salvo que --redo la mueva;
6. sube main y la etiqueta al remoto (origin, cuya dirección de subida es
   GitHub; --redo sube la etiqueta con --force).  Si GitHub ya tiene la
   etiqueta se le pregunta a la dirección de subida, porque el remoto puede
   no tener una dirección de la que bajar;
7. en GitHub hace la versión de la etiqueta, o conserva la que haya, y le
   adjunta los archivos, en lugar de los que tengan el mismo nombre.

Terminada la publicación, en dist/ quedan solo el RPM (que
packaging/build-rpm.sh copia allí y deja también en build/rpm/) y el ZIP
del código (de build/release/), cada uno en lugar de los de versiones
anteriores; el código fuente del depósito, que tiene los mismos archivos
que el ZIP, no se guarda allí.  Al final se borran build/release/ (donde
se hacen el ZIP, SHA256SUMS y su firma) y build/zenodo/, porque GitHub y
Zenodo ya tienen lo demás.

Antes de hacer nada, muestra las órdenes que va a correr y pregunta; con
--yes no pregunta, y con --dry-run solo las muestra.  Las notas de una
versión nueva son --notes, --notes-file o, si no, las que hace GitHub con
los commits; una versión que ya está conserva sus notas.

El repositorio de GitHub sale de la dirección de subida del remoto.

El depósito para Zenodo se reúne en build/zenodo/ después de la etiqueta
(tools/zenodo.py collect: el árbol de la etiqueta, firmado, con SHA256SUMS
y la clave pública), y al final se sube a Zenodo y se publica (el token
está en $ZENODO_TOKEN o en el llavero), salvo con --no-zenodo.  Allí se
publica con un DOI nuevo; con --zenodo-draft queda como borrador, para
publicarlo a mano.
"""

import argparse
import glob
import os
import re
import shlex
import shutil
import subprocess
import sys

if sys.version_info < (3, 14):
    sys.exit("krunner-org-roam needs Python 3.14 or later.")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

NAME = "krunner-org-roam"
BRANCH = "main"
SPEC = os.path.join("packaging", f"{NAME}.spec")
#  La clave pública que va con cada versión, y que comprueba todas sus firmas
PUBLIC_KEY = os.path.join("packaging", f"RPM-GPG-KEY-{NAME}")
#  Lo que se publica, además del RPM, se hace en build/release/, no en dist/:
#  en local, dist/ guarda solo el RPM, el ZIP y el .tar.gz del código, lo
#  último de cada clase
OUT = os.path.join("build", "release")
SUMS = os.path.join(OUT, "SHA256SUMS")


#  Quien firma la etiqueta lleva el correo de la clave, para que
#  GitHub la muestre como verificada (no cambia el de los commits)
TAGGER = ("-c", "user.email=nivaca@fastmail.com")


def zip_file() -> str:
    """The ZIP of the source that is published: build/release/NAME-VERSION.zip."""
    return os.path.join(OUT, f"{NAME}-{VERSION}.zip")


#  What dist/ keeps besides the RPM, the newest of each kind: (file, pattern
#  of the older ones). VERSION is set below, so this is a function.
def kept() -> tuple[tuple[str, str], ...]:
    return ((zip_file(), f"{NAME}-*.zip"),)


#  Lo que dist/ ya no guarda: el código fuente del depósito (lo mismo que el
#  ZIP), que se borra si queda alguno de antes.
NOT_KEPT = (f"{NAME}-*-source.tar.gz",)

COPR_PROJECT = NAME             # (of the copr-cli user, nivaca)


def zenodo_token() -> bool:
    """Whether tools/zenodo.py finds a Zenodo token, in $ZENODO_TOKEN or
    in the desktop keyring (secret-tool)."""
    tool = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "tools", "zenodo.py")
    done = subprocess.run([sys.executable, tool, "check-token"],
                          capture_output=True, check=False)
    return done.returncode == 0


def spec_query(fmt: str) -> str:
    try:
        return subprocess.run(
            ["rpmspec", "-q", "--srpm", "--qf", fmt, SPEC],
            cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("release.py: rpmspec cannot read the spec (sudo dnf install rpm-build)")


#  The version is the spec's: a new one is made with
#  rpmdev-bumpspec -n X.Y -c "..." packaging/krunner-org-roam.spec
VERSION = spec_query("%{version}")
TAG = f"v{VERSION}"


def signing_key() -> str:
    """The project's signing key, as packaging/build-rpm.sh pins it."""
    with open(os.path.join(ROOT, "packaging", "build-rpm.sh"), encoding="utf-8") as f:
        m = re.search(r'SIGNING_KEY="\$\{SIGNING_KEY:-([0-9A-F]{40})\}"', f.read())
    return m.group(1) if m else ""


def rpm_nvr() -> str:
    """NAME-VERSION-RELEASE of the RPM that packaging/build-rpm.sh makes, as
    its spec says (krunner-org-roam-1.1-1.fc45)."""
    return spec_query("%{name}-%{version}-%{release}")


def rpm() -> str:
    return os.path.join("build", "rpm", "RPMS", "noarch", rpm_nvr() + ".noarch.rpm")


def srpm() -> str:
    return os.path.join("build", "rpm", "SRPMS", rpm_nvr() + ".src.rpm")


class Release:
    """The steps, run (or only shown) in order."""

    def __init__(self, args):
        self.args = args
        self.planned = []           # (description, command, folder)

    # ---- running -------------------------------------------------------- #
    def read(self, *command, check=True, cwd=ROOT) -> str:
        """The output of COMMAND (which only reads, so it runs even with
        --dry-run)."""
        out = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        if check and out.returncode != 0:
            sys.exit(f"release.py: {shlex.join(command)}: "
                     f"{(out.stderr or out.stdout).strip()}")
        return out.stdout.strip() if out.returncode == 0 else ""

    def plan(self, description: str, *command, cwd=ROOT):
        self.planned.append((description, list(command), cwd))

    def run_plan(self):
        if not self.planned:
            print("Nothing to do.")
            return
        print(f"Releasing {TAG}:")
        for description, command, cwd in self.planned:
            where = "" if cwd == ROOT else f"(in {cwd}) "
            print(f"\n  # {description}\n  {where}{shlex.join(command)}")
        print()
        if self.args.dry_run:
            return
        if not self.args.yes:
            answer = input("Run these commands? [y/N] ").strip().lower()
            if answer not in ("y", "yes", "s", "sí", "si"):
                sys.exit("Nothing done.")
        for description, command, cwd in self.planned:
            print(f"\n==> {description}", flush=True)
            if subprocess.run(command, cwd=cwd).returncode != 0:
                sys.exit(f"release.py: failed: {shlex.join(command)}\n"
                         "The steps before it were done; after fixing the cause, "
                         "run the script again (with --redo if the tag was "
                         "already moved).")
        print(f"\nReleased {TAG}.")

    # ---- checks --------------------------------------------------------- #
    def check(self):
        tools = ("git", "gpg", "gh")
        tools += ("rpmbuild",) + (() if self.args.no_copr else ("copr-cli",))
        for tool in tools:
            if not shutil.which(tool):
                sys.exit(f"release.py: {tool} is not installed")
        #  Todo se firma, siempre: sin la clave no hay versión
        key = signing_key()
        if not key or subprocess.run(["gpg", "--batch", "--list-secret-keys", key],
                                     capture_output=True).returncode != 0:
            sys.exit(f"release.py: the signing key {key or '(none)'} is not in this "
                     "machine's gpg keyring; import it first (see packaging/COPR.org)")
        if not os.path.isfile(os.path.join(ROOT, PUBLIC_KEY)):
            sys.exit(f"release.py: there is no {PUBLIC_KEY}, the public key published "
                     "with the release")
        self.read("git", "rev-parse", "--git-dir")      # (stops if not a repository)
        branch = self.read("git", "rev-parse", "--abbrev-ref", "HEAD")
        if branch != BRANCH:
            sys.exit(f"release.py: on branch {branch}, not {BRANCH}")
        if self.read("git", "status", "--porcelain"):
            message = "there are changes not committed (see git status)"
            if not self.args.dry_run:
                sys.exit(f"release.py: {message}")
            print(f"release.py: (dry run) {message}", file=sys.stderr)

    def push_urls(self) -> list[str]:
        return self.read("git", "remote", "get-url", "--push", "--all",
                         self.args.remote).split("\n")

    def repo(self) -> tuple[str, str]:
        """(owner/name, push address) of GitHub, from the remote."""
        for url in self.push_urls():
            m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
            if m:
                return m[1], url
        sys.exit(f"release.py: the remote {self.args.remote} does not push "
                 "to github.com (git remote -v)")

    # ---- steps ---------------------------------------------------------- #
    def tests(self):
        if not self.args.no_tests:
            #  (a la vez, cada archivo en su proceso: tools/test.py)
            self.plan("Run the tests", sys.executable,
                      os.path.join("tools", "test.py"))

    def build(self):
        # El ZIP sale siempre de HEAD (git archive), también con --no-build.
        self.plan("Make the ZIP of the source", "git", "archive", "--format=zip",
                  f"--prefix={NAME}-{VERSION}/", "--output", zip_file(), "HEAD")
        if self.args.no_build:
            for f in self.files:
                if f == zip_file():
                    continue
                if not os.path.isfile(os.path.join(ROOT, f)):
                    sys.exit(f"release.py: there is no {f} (leave out --no-build "
                             "to make it)")
            return
        self.plan("Make the signed RPM", "packaging/build-rpm.sh", "--sign")

    def sign(self):
        """Every file published signed (FILE.asc), with SHA256SUMS and its
        signature, and each signature checked with only the public key
        published."""
        signed = [f for f in self.files if f != PUBLIC_KEY]
        if not self.args.dry_run:
            os.makedirs(os.path.join(ROOT, OUT), exist_ok=True)
        self.plan("Sign the files, and check each signature with the published key",
                  sys.executable, os.path.join("tools", "sign_release.py"), "--key",
                  signing_key(), "--public", PUBLIC_KEY, "--sums", SUMS, *signed)
        self.files = signed + [f + ".asc" for f in signed] + [SUMS, SUMS + ".asc",
                                                              PUBLIC_KEY]

    def tag(self, url: str):
        head = self.read("git", "rev-parse", "HEAD")
        tagged = self.read("git", "rev-parse", "--verify", "--quiet",
                           f"refs/tags/{TAG}^{{commit}}", check=False)
        if tagged == head:
            pass
        elif tagged and not self.args.redo:
            sys.exit(f"release.py: {TAG} is already the tag of {tagged[:7]}, not of "
                     f"HEAD ({head[:7]}); --redo moves it (and replaces the files "
                     "of the releases)")
        else:
            self.plan("Move the tag to HEAD, signed" if tagged else "Tag HEAD, signed",
                      "git", *TAGGER, "tag", "--force", "--sign", "--local-user", signing_key(),
                      TAG, "--message", TAG)
            self.plan("Check the signature of the tag", "git", "tag", "--verify", TAG)
        self.plan(f"Push {BRANCH}", "git", "push", self.args.remote, BRANCH)
        #  With --redo the tag is always pushed with --force
        if self.args.redo:
            self.plan("Push the tag (replacing it on GitHub)", "git", "push",
                      "--force", self.args.remote, f"refs/tags/{TAG}")
            return
        #  Se pregunta a la dirección de subida (el remoto puede no tener de dónde bajar)
        out = self.read("git", "ls-remote", "--tags", url, f"refs/tags/{TAG}^{{}}",
                        check=False)
        there = out.split()[0] if out else ""
        if there and there != head:
            sys.exit(f"release.py: on github.com, {TAG} is the tag of "
                     f"{there[:7]}; --redo moves it")
        if there != head:
            self.plan("Push the tag", "git", "push", self.args.remote, f"refs/tags/{TAG}")

    def notes(self) -> list[str]:
        if self.args.notes_file:
            return ["--notes-file", self.args.notes_file]
        if self.args.notes:
            return ["--notes", self.args.notes]
        return ["--generate-notes"]

    def github(self, repo: str):
        exists = subprocess.run(["gh", "release", "view", TAG, "--repo", repo],
                                cwd=ROOT, capture_output=True).returncode == 0
        if exists:
            self.plan("GitHub: attach the files to the release (replacing those there)",
                      "gh", "release", "upload", TAG, *self.files, "--clobber",
                      "--repo", repo)
        else:
            self.plan("GitHub: make the release", "gh", "release", "create", TAG,
                      *self.files, "--title", TAG, "--verify-tag", *self.notes(),
                      "--repo", repo)

    def copr(self):
        if self.args.no_build and not os.path.isfile(os.path.join(ROOT, srpm())):
            sys.exit(f"release.py: there is no {srpm()} (leave out --no-build to make it)")
        self.plan(f"Copr: build the RPM (project {COPR_PROJECT})", "copr-cli", "build",
                  COPR_PROJECT, srpm())

    # ---- all ------------------------------------------------------------ #
    def zenodo_collect(self):
        """The deposit of the release for Zenodo, in build/zenodo/ (tools/zenodo.py): the tree of the tag, signed,
        with SHA256SUMS and the public key, each signature checked with only that key."""
        self.plan("Zenodo: collect the deposit in build/zenodo/", sys.executable, "tools/zenodo.py", "collect",
                  "--tag", TAG)

    def zenodo_upload(self):
        """Unless --no-zenodo, build/zenodo/ uploaded to Zenodo and published (with
        --zenodo-draft, only as a draft, published there by hand)."""
        if self.args.no_zenodo:
            return
        # (sin token se para aquí, antes de hacer nada, y no al final de la versión)
        if not zenodo_token() and not self.args.dry_run:
            sys.exit("release.py: the upload to Zenodo needs a token (see tools/zenodo.py check-token); "
                     "--no-zenodo leaves it out")
        publish = [] if self.args.zenodo_draft else ["--publish"]
        what = " as a draft (not published)" if self.args.zenodo_draft else " and publish it"
        self.plan("Zenodo: upload the deposit" + what, sys.executable, "tools/zenodo.py", "upload", *publish)

    def __call__(self):
        args = self.args
        self.files = [rpm(), zip_file(), PUBLIC_KEY]
        self.check()
        repo, url = self.repo()
        self.tests()
        self.build()
        self.sign()
        #  Copr va primero: si su compilación falla, nada llega a GitHub
        if not args.no_copr:
            self.copr()
        self.tag(url)
        self.zenodo_collect()
        self.github(repo)
        self.zenodo_upload()
        self.clean_up()
        self.run_plan()

    def clean_up(self):
        """Once all is published: dist/ keeps the RPM (copied by build-rpm.sh)
        and the ZIP, the newest of each; the rest of build/ is deleted, as it
        is on GitHub and on Zenodo."""
        self.plan("Keep the ZIP in dist/, in place of older ones",
                  sys.executable, os.path.join("tools", "release.py"), "--keep-in-dist")
        self.plan("Delete what was published from build/ (only the RPM stays there)",
                  "rm", "-rf", OUT, os.path.join("build", "zenodo"))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="tools/release.py",
        description=f"Publish {TAG} on GitHub, with the signed RPM, "
                    "the ZIP of the source and the signatures of the files, and build "
                    "it on Copr.")
    parser.add_argument("--redo", action="store_true",
                        help=f"move {TAG} to HEAD if it is on another commit (here and "
                             "on GitHub), and replace the files of the releases")
    notes = parser.add_mutually_exclusive_group()
    notes.add_argument("--notes", metavar="TEXT", help="the notes of a new release")
    notes.add_argument("--notes-file", metavar="FILE",
                       help="the notes of a new release, from FILE")
    parser.add_argument("--no-build", action="store_true",
                        help="use the RPM in build/rpm/, without making it again")
    parser.add_argument("--no-tests", action="store_true",
                        help="don't run the tests first")
    parser.add_argument("--no-copr", action="store_true",
                        help="do not send it to Copr")
    parser.add_argument("--remote", default="origin",
                        help="the remote to push to (default: origin)")
    parser.add_argument("--no-zenodo", action="store_true",
                        help="don't upload build/zenodo/ to Zenodo (by default it is uploaded and "
                             "published, with the token in $ZENODO_TOKEN or the keyring)")
    parser.add_argument("--zenodo-draft", action="store_true",
                        help="upload it to Zenodo as a draft, not published")
    parser.add_argument("--zenodo", action="store_true",
                        help="(the upload to Zenodo is made always now, unless --no-zenodo: kept "
                             "for older scripts)")
    parser.add_argument("--keep-in-dist", action="store_true",
                        help="only copy the ZIP of build/release/ to dist/, in place of "
                             "older ones (the release does it at the end)")
    parser.add_argument("-n", "--dry-run", action="store_true", help="only show the commands")
    parser.add_argument("-y", "--yes", action="store_true",
                        help="do not ask before running them")
    args = parser.parse_args(argv)
    if args.notes_file:
        args.notes_file = os.path.abspath(args.notes_file)
    if args.keep_in_dist:
        sys.exit(keep_in_dist())
    Release(args)()


def keep_in_dist(root: str = ROOT) -> int:
    """Copies the ZIP of build/release/ to dist/, deleting its older
    versions there, and the source tarballs dist/ no longer keeps."""
    # Copias, no movimientos: la publicación borra build/ después.
    dist = os.path.join(root, "dist")
    os.makedirs(dist, exist_ok=True)
    for made, pattern in kept():
        source = os.path.join(root, made)
        if not os.path.isfile(source):
            print(f"release.py: there is no {made}", file=sys.stderr)
            return 1
        name = os.path.basename(source)
        for old in glob.glob(os.path.join(dist, pattern)):
            if os.path.basename(old) != name:
                os.remove(old)
        shutil.copy2(source, os.path.join(dist, name))
        print(f"Kept {name} in dist/")
    # Fuera los de clases que ya no se guardan
    for pattern in NOT_KEPT:
        for old in glob.glob(os.path.join(dist, pattern)):
            os.remove(old)
            print(f"Deleted {os.path.basename(old)} from dist/")
    return 0


if __name__ == "__main__":
    main()
