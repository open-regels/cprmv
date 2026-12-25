#!/bin/sh
# Builds the CPRMV specification of the version in package.json. It runs in the
# image of build.Dockerfile, started by scripts/build-spec.sh; it installs and
# downloads nothing itself, apart from the npm packages in package-lock.json.
#
# It writes the generated sources (Markdown and puml/), the diagrams in media/,
# public/<version>/ and serve_api/respec/<version>/ and the top level of
# serve_api/respec/. The folders of earlier versions are never written.
set -eu
cd "$(dirname "$0")"

# 1. The version, MAJOR.MINOR.PATCH, checked as a whole before it names a folder.
version=$(node -p "require('./package.json').version")
if ! expr "$version" : '[0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*$' >/dev/null; then
  echo "build.sh: version '$version' in package.json is not MAJOR.MINOR.PATCH" >&2
  exit 1
fi
out=public/$version
served=../serve_api/respec

# The npm packages exactly as locked; replaces a node_modules from another machine.
npm ci --no-audit --no-fund

# 2. The generated sources, from nothing, so a renamed class leaves no file behind.
rm -f puml/*.puml media/class.*.png ch03.md methods.md modules.md api.md
python3 shaclgen.py

# 3. The HTML, into an empty public/<version>/, so a file dropped from template/
#    does not linger.
rm -rf "${out:?}"
mkdir -p "$out"
npx respec --no-sandbox --localhost --src index.html --out "$out/index.html"

# 4. Without the file:// prefixes of the local render (#24: no sed -i, which
#    differs between GNU and BSD). Only the literal prefix: the old 's/file...//g'
#    also cut "file" and the next three characters out of the text and links
#    ("Application Profile (CPSV-AP)" became "Application ProPSV-AP)").
sed 's#file://##g' "$out/index.html" > "$out/index.html.tmp"
mv "$out/index.html.tmp" "$out/index.html"

# 5. The diagrams, and the static files next to the HTML. user.home: the user
#    build-spec.sh runs as has no home in the image, and Java would otherwise write
#    its preferences to a folder named '?' in the checkout.
java -Djava.awt.headless=true -Duser.home="${HOME:-/tmp}" \
  -jar "$PLANTUML_JAR" --format png --output-dir ../media puml/*.puml
# template/ has a media/ of its own (the logos): the diagrams go in beside them.
cp -R template/. "$out/"
cp -R media/. "$out/media/"

# 6. The PDF.
(cd "$out" && pandoc index.html -t latex -o cprmv.pdf -H ../../fix_enum.tex)

# 7. What the API serves: this version, and the same at the top level. Both are
#    emptied first; at the top level everything but the version folders goes.
rm -rf "${served:?}/$version"
for entry in "$served"/*; do
  case ${entry##*/} in
    [0-9]*.[0-9]*.[0-9]*) ;;
    *) rm -rf "$entry" ;;
  esac
done
mkdir -p "$served/$version"
cp -R "$out/." "$served/$version/"
cp -R "$out/." "$served/"

echo "build.sh: built the specification $version"
