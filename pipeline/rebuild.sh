#!/bin/bash
# Rebuild languages and run every step that must follow a rebuild, in the right order (see ../MAINTAINING.md).
#
#   ./rebuild.sh swahili-sw somali-so         # rebuild these languages from scratch
#   KEEP=1 ./rebuild.sh swahili-sw            # continue an interrupted build (keeps _work/<code>)
#   SKIP_BUILD=1 ./rebuild.sh swahili-sw      # only the checks that follow a build
#
# Paths to the outside resources (set them here or in the environment):
RW=${RW:-$HOME/rw}                    # hun/ (Hunspell collections), unimorph/, ebible/, bible-corpus/   (README, "Real-word check")
MLMORPH=${MLMORPH:-$HOME/morph/drav/mlmorph/malayalam.a};  FST_INFL=${FST_INFL:-$HOME/morph/sfst/build/src/fst-infl}
THAMIZHI=${THAMIZHI:-$HOME/morph/drav/thamizhi-morph/FST-Models};  FLOOKUP=${FLOOKUP:-$HOME/morph/foma/foma/build/flookup}
JOBS=${JOBS:-2}                       # languages built at the same time
LOGS=${LOGS:-../_work/_logs}

cd "$(dirname "$0")" || exit 1
[ $# -gt 0 ] || { sed -n 2,7p "$0"; exit 1; }
mkdir -p "$LOGS"

build() {
  l=$1
  [ -n "$KEEP" ] || rm -rf "../_work/$l"
  if python3 build_bank.py --lang "$l" > "$LOGS/$l.log" 2>&1 && tail -1 "$LOGS/$l.log" | grep -q "ALL DONE"; then echo "built $l"; else echo "FAILED $l (see $LOGS/$l.log)"; fi
}
export -f build; export KEEP LOGS
[ -n "$SKIP_BUILD" ] || printf "%s\n" "$@" | xargs -P "$JOBS" -I{} bash -c 'build {}'

echo "real-word check"
python3 realwords.py --hunspell "$RW/hun" --unimorph "$RW/unimorph" --ebible "$RW/ebible" --bible "$RW/bible-corpus" --lang "$@" > "$LOGS/realwords.log" 2>&1 || echo "realwords.py FAILED (see $LOGS/realwords.log)"
for l in "$@"; do     # analyser checks come after realwords.py, which rewrites the file they add to
  [ "$l" = malayalam-ml ] && python3 morphcheck.py malayalam-ml --mlmorph "$MLMORPH" --fst-infl "$FST_INFL" | head -1
  [ "$l" = tamil-ta ] && python3 morphcheck.py tamil-ta --thamizhi "$THAMIZHI" --flookup "$FLOOKUP" | head -1
done
for l in "$@"; do     # the Turkic languages with a morphology layer need it rebuilt too (needs the HFST tools)
  [ -d "_morph/$l" ] && echo "NOTE: $l has a morphology layer: run  python3 morph.py $l --tools <hfst bin folder>  and then this script again with SKIP_BUILD=1"
done
python3 -c "import build_bank as B; B.write_index('../app/data')"
echo "audit"
python3 audit.py --metrics 5 "$@"
