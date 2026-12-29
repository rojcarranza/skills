#!/bin/sh
# The script of the onboard skill. It keeps the book in onboard-book/ true to the code: it fills in
# quoted code from Git, refuses a chapter it cannot check, and says which passages are out of date.
#
#   book.sh start TITLE   make the folder, kept out of Git; --commit before TITLE leaves it in
#   book.sh build         fill in commits and quotes, check every chapter, write index.html
#   book.sh status        which passages are out of date, and whether to update or rebuild
#   book.sh update        the same, and hold the chapters as they are, for "done" to compare
#   book.sh diff          what changed in the files the book used, since it was last current
#   book.sh done          check that an update is whole, and record the commit the book is current at
#   book.sh open          refresh the page and note that the reader has seen it
#
# Run it from anywhere inside the project. Needs Git and awk, and curl once for Mermaid, which is
# kept in ONBOARD_CACHE, by default ~/.cache/onboard. It never commits, and sends nothing anywhere.
# Exit 0 means yes, 1 refused, 2 the script could not judge.
#
# A passage is out of date unless its lines are known to read the same: whatever cannot be read
# counts as changed.
set -eu
# Bytes, so every awk counts alike and no locale changes a comparison or a sort.
LC_ALL=C
export LC_ALL

MERMAID_VERSION=11.17.2
MERMAID_SHA256=581ed7d74bd9048d0e3a91363927d72ef22942d7722546b27f7cc29e35390eb8

stop() { echo "book: $*" >&2; exit 2; }

skill=$(cd "$(dirname "$0")/.." && pwd) || stop "cannot find the skill's folder"
top=$(git rev-parse --show-toplevel 2>/dev/null) || stop "this is not a Git repository"
cd "$top" || stop "cannot enter $top"
now=$(git rev-parse --verify -q 'HEAD^{commit}') || stop "this repository has no commit yet"
book=onboard-book
# macOS's mktemp ignores TMPDIR unless it is given a path, and a sandbox may allow no other temporary folder.
work=$(mktemp -d "${TMPDIR:-/tmp}/book.XXXXXX") || stop "cannot make a temporary folder in ${TMPDIR:-/tmp}"
trap 'rm -rf "$work"' EXIT
trap 'exit 2' HUP INT TERM
tab=$(printf '\t')

need_book() {
  [ -f "$book/book.txt" ] || stop "there is no book yet: run book.sh start \"A title\""
  ls "$book"/chapters/*.html >/dev/null 2>&1 || stop "$book/chapters holds no chapter yet"
}

# A book kept in Git may come back with CRLF line ends on Windows.
setting() { tr -d '\r' <"$book/book.txt" | sed -n "s/^$1=//p" | tail -1; }

set_setting() { # name value
  grep -v "^$1=" "$book/book.txt" >"$work/book.txt" || :
  printf '%s=%s\n' "$1" "$2" >>"$work/book.txt"
  cat "$work/book.txt" >"$book/book.txt"
}

# A person's own Git settings may change what diff prints, so each is set where it is used.
git_plain() {
  git --literal-pathspecs -c core.quotePath=false "$@"
}

# The files of the project that differ from the last commit. The book's own files are not among them.
edited_files() { git diff --name-only "$now" -- . ":(exclude)$book"; }

say_edited() {
  edited_files >"$work/edited"
  [ -s "$work/edited" ] || return 0
  echo "files with changes that are not committed: $(awk 'END { print NR }' "$work/edited"). The book covers the last commit, so read these with git show HEAD:<path>"
  sed 's/^/  /' "$work/edited"
}

fetch_mermaid() {
  [ ! -s "$book/mermaid.min.js" ] || return 0
  kept=${ONBOARD_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/onboard}/mermaid-$MERMAID_VERSION.min.js
  if [ ! -f "$kept" ]; then
    mkdir -p "$(dirname "$kept")"
    curl -fsSL --retry 2 -o "$kept.$$" \
      "https://cdn.jsdelivr.net/npm/mermaid@$MERMAID_VERSION/dist/mermaid.min.js" ||
      { rm -f "$kept.$$"; return 1; }
    # From standard input: for a file whose name holds a backslash, sha256sum puts one before the hash too.
    if command -v sha256sum >/dev/null; then sum=$(sha256sum <"$kept.$$"); else sum=$(shasum -a 256 <"$kept.$$"); fi
    [ "${sum%% *}" = "$MERMAID_SHA256" ] || { rm -f "$kept.$$"; return 1; }
    mv "$kept.$$" "$kept"
  fi
  cat "$kept" >"$book/mermaid.min.js"
}

# Reads every chapter into tab-separated tables:
#   passages  chapter id commit kind
#   sources   chapter id commit path first last     (path empty for a commit)
#   quotes    chapter id commit path first last file-with-the-quoted-text
#   words     word short-meaning id
#   links     id place               ids  id
#   errors    what a person must mend
scan() {
  rm -rf "$work/quoted"; mkdir "$work/quoted"
  : >"$work/passages"; : >"$work/sources"; : >"$work/quotes"; : >"$work/words"; : >"$work/uses"
  : >"$work/errors"; : >"$work/links"; : >"$work/ids"
  set -- "$book"/chapters/*.html
  [ ! -f "$book/changes.html" ] || set -- "$@" "$book/changes.html"
  awk -v now="$now" -v out="$work" '
    function bad(text) { print chapter ":" row ": " text >>(out "/errors") }
    function attr(tag, name,   at, rest) {
      at = index(tag, " " name "=\"")
      if (!at) return ""
      rest = substr(tag, at + length(name) + 3)
      return substr(rest, 1, index(rest, "\"") - 1)
    }
    function plain(text) {
      gsub(/&lt;/, "<", text); gsub(/&gt;/, ">", text); gsub(/&quot;/, "\"", text)
      gsub(/&#39;/, "\047", text); gsub(/&amp;/, "\\&", text)
      return text
    }
    # The page is opened by a person who trusts it, and its text comes from a repository. So only what
    # is listed here passes, in one plain spelling that a browser and this script read alike.
    function tags(text, place,   tag, name, key, value) {
      while (index(text, "<")) {
        text = substr(text, index(text, "<"))
        if (!match(text, /^<\/?[a-z][a-z0-9]*( [a-z-]+="[^"<>]*")* *\/?>/)) {
          bad("write each whole tag on one line, as <name attribute=\"value\">, and < as &lt;")
          text = substr(text, 2); continue
        }
        tag = substr(text, 1, RLENGTH); text = substr(text, RLENGTH + 1)
        name = tag; sub(/^<\/?/, "", name); sub(/[^a-z0-9].*/, "", name)
        if (!((place, name) in allowed)) bad("<" name "> is not allowed " rule[place])
        if (place == "around" && tag ~ /^<script/ && tag !~ / src=/) bad("<script> is not allowed " rule[place])
        sub(/^<\/?[a-z0-9]+/, "", tag)
        while (match(tag, /^ [a-z-]+="[^"]*"/)) {
          key = value = substr(tag, 2, RLENGTH - 2); tag = substr(tag, RLENGTH + 1)
          sub(/=.*/, "", key); value = substr(value, length(key) + 3)
          if (!((place, key "=") in allowed) && !(place == "in" && key ~ /^data-/)) bad(key "= is not allowed " rule[place])
          if (place == "around" && (key == "src" || key == "href") && value !~ /^(\.\.\/)?[a-z.-]+$/) bad(key "=\"" value "\" is not allowed " rule[place])
          if (place == "in" && key == "id" && name != "section" && name != "article") bad("only a passage and a chapter have an id")
          if (place == "in" && key == "href") {
            if (value !~ /^(https:\/\/|#)/) bad("a link goes to https:// or to a #passage of this book")
            if (value ~ /^#/) print substr(value, 2) "\t" chapter ":" row >>(out "/links")
          }
        }
      }
    }
    function trim(text) { sub(/^ +/, "", text); sub(/ +$/, "", text); return text }
    # Sets path, first and last. A source is path:12, path:12-30 or commit:abc123.
    function source(text,   at, lines) {
      path = ""; first = last = 0
      if (text ~ /^commit:[0-9a-f]+$/) return 1
      for (at = length(text); at > 0 && substr(text, at, 1) != ":"; at--);
      if (at < 2) return 0
      path = substr(text, 1, at - 1); lines = substr(text, at + 1)
      if (lines !~ /^[0-9]+(-[0-9]+)?$/) return 0
      first = last = lines
      sub(/-.*/, "", first); sub(/.*-/, "", last)
      first += 0; last += 0
      return first > 0 && last >= first
    }
    function finish_chapter() {
      if (!chapter || loose) {
        if (loose && state != "after") bad("the page needs its <!-- chapter --> and <!-- /chapter --> lines")
        return
      }
      if (state != "after") bad("the chapter needs its <!-- chapter --> and <!-- /chapter --> lines")
      if (inside) bad("passage " id " is not closed")
      if (articles != 1) bad("a chapter has one <article>")
      if (!count) bad("the chapter has no passage")
    }
    BEGIN {
      rule["in"] = "in a chapter: it holds text, lists, tables, code and diagrams only, no script, style, picture, frame or form"
      rule["around"] = "around a chapter: only what assets/chapter.html has there"
      list = "article section div h1 h2 h3 h4 p span a b strong i em sub sup br hr ul ol li dl dt dd table caption thead tbody tr th td pre code kbd blockquote dfn details summary class= id= href= title= start= colspan= rowspan="
      for (i = split(list, parts, " "); i > 0; i--) allowed["in", parts[i]]
      list = "html head meta title link body main script lang= charset= name= content= rel= href= src= id="
      for (i = split(list, parts, " "); i > 0; i--) allowed["around", parts[i]]
    }
    FNR == 1 {
      finish_chapter()
      chapter = FILENAME; sub(/.*\//, "", chapter)
      state = "before"; inside = quoting = drawing = count = articles = 0
      # The page of changes tells of the past, so it has no passages to keep true.
      loose = chapter == "changes.html"
    }
    { row = FNR; line = $0; sub(/\r$/, "", line) }
    line ~ /<!-- \/?chapter -->/ {
      if (line !~ /^[ \t]*<!-- \/?chapter -->[ \t]*$/) bad("a <!-- chapter --> line holds nothing else")
      if (line ~ /\/chapter/) state = state == "in" ? "after" : "broken"
      else { if (state != "before") bad("a file has one <!-- chapter --> line"); state = "in" }
      next
    }
    state != "in" { if (tolower(line) != "<!doctype html>") tags(line, "around"); next }

    # What follows a closing </pre> on its line goes on to the checks below.
    quoting {
      end = index(line, "</pre>")
      text = end ? substr(line, 1, end - 1) : line
      if (index(text, "<")) bad("write < as &lt; inside code")
      print plain(text) >quoted
      if (!end) next
      close(quoted); quoting = 0
    }
    drawing {
      end = index(line, "</pre>")
      if (index(end ? substr(line, 1, end - 1) : line, "<")) bad("write < as &lt; inside a diagram")
      if (!end) next
      drawing = 0
    }
    end {
      line = substr(line, end + 6); end = 0
      if (line ~ /<pre/) bad("give each <pre> its own line")
    }
    { tags(line, "in") }
    line ~ /<pre.*<pre/ { bad("give each <pre> its own line") }
    loose {
      if (line ~ /<pre/ && line !~ /<pre class="diagram">/) bad("the page of changes shows no code, it links to the passage")
      if (line ~ /<section/) bad("the page of changes has no passages, it links to them")
    }
    !loose && !inside && line !~ /^[ \t]*(<section [^>]*>.*|<article [^>]*>|<\/article>|<h1>.*<\/h1>)?[ \t]*$/ {
      bad("this is outside a passage, so nothing says where it comes from")
    }
    line ~ /<article / {
      tag = line; sub(/.*<article/, "<article", tag); sub(/>.*/, ">", tag)
      id = attr(tag, "id")
      if (id !~ /^[a-z][a-z0-9-]*$/ || attr(tag, "data-title") == "") bad("a chapter needs an id of small letters, digits and dashes, and a data-title")
      if (id in seen) bad("the id " id " is used twice, here and in " seen[id])
      seen[id] = chapter; articles++
    }
    !loose && line ~ /<section/ && line !~ /^[ \t]*<section / { bad("start a line with <section") }
    !loose && line ~ /<\/section>/ && line !~ /<\/section>[ \t]*$/ { bad("end the line after </section>") }

    !loose && line ~ /<section / {
      if (inside) bad("passage " id " is not closed before the next one")
      tag = line; sub(/.*<section/, "<section", tag); sub(/>.*/, ">", tag)
      inside = 1; count++
      id = attr(tag, "id"); commit = attr(tag, "data-commit"); kind = attr(tag, "data-kind")
      why = since = ""; isname = attr(tag, "data-word") != ""
      if (id !~ /^[a-z][a-z0-9-]*$/) bad("a passage needs an id of small letters, digits and dashes")
      else if (id in seen) bad("the id " id " is used twice, here and in " seen[id])
      seen[id] = chapter
      if (kind != "stated" && kind != "inferred") bad("passage " id " needs data-kind=\"stated\" or \"inferred\"")
      if (commit == "new") commit = now
      if (commit !~ /^[0-9a-f]+$/) { bad("passage " id " needs data-commit=\"new\", or the commit it was written from"); commit = "none" }
      print chapter "\t" id "\t" commit "\t" kind >>(out "/passages")
      total = split(plain(attr(tag, "data-src")), parts, ";"); good = 0
      for (i = 1; i <= total; i++) {
        text = trim(parts[i])
        if (text == "") continue
        if (!source(text)) { bad("passage " id " has a source that cannot be read: " text); continue }
        good++
        from[id, good] = path; low[id, good] = first; high[id, good] = last
        print chapter "\t" id "\t" (path == "" ? substr(text, 8) : commit) "\t" path "\t" first "\t" last >>(out "/sources")
      }
      sources[id] = good
      if (!good) bad("passage " id " names no source in data-src")
      if (isname) {
        since = attr(tag, "data-since")
        if (since !~ /^[0-9a-f]+$/) bad("the word " attr(tag, "data-word") " needs data-since, the commit that introduced it")
        else print chapter "\t" id "\t" since "\t\t0\t0" >>(out "/sources")
        if (attr(tag, "data-short") == "") bad("the word " attr(tag, "data-word") " needs data-short, its meaning in one line")
        print plain(attr(tag, "data-word")) "\t" plain(attr(tag, "data-short")) "\t" id >>(out "/words")
      }
    }
    isname && inside && line ~ /class="why" data-kind="(stated|inferred)"/ { why = 1 }

    {
      rest = line
      while ((at = index(rest, "<dfn"))) {
        rest = substr(rest, at); tag = substr(rest, 1, index(rest, ">"))
        print plain(attr(tag, "data-word")) "\t" chapter ":" FNR >>(out "/uses")
        rest = substr(rest, 5)
      }
    }

    line ~ /<pre/ {
      tag = line; sub(/.*<pre/, "<pre", tag); tag = substr(tag, 1, index(tag, ">"))
      after = substr(line, index(line, tag) + length(tag))
      if (tag ~ /class="diagram"/) {
        at = index(after, "</pre>")
        if (index(at ? substr(after, 1, at - 1) : after, "<")) bad("write < as &lt; inside a diagram")
        drawing = !at; next
      }
      if (loose) next
      if (!source(plain(attr(tag, "data-quote"))) || path == "") { bad("code needs data-quote=\"path:first-last\", and a diagram class=\"diagram\""); next }
      covered = 0
      for (i = 1; i <= sources[id]; i++)
        if (from[id, i] == path && low[id, i] <= first && high[id, i] >= last) covered = 1
      if (!covered) bad("passage " id " quotes " path ":" first "-" last ", which its data-src does not cover")
      quoted = out "/quoted/" (++quotes)
      printf "" >quoted
      print chapter "\t" id "\t" commit "\t" path "\t" first "\t" last "\t" quoted >>(out "/quotes")
      at = index(after, "</pre>")
      if (index(at ? substr(after, 1, at - 1) : after, "<")) bad("write < as &lt; inside code")
      if (at) { if (at > 1) print plain(substr(after, 1, at - 1)) >quoted; close(quoted) }
      else { if (after != "") print plain(after) >quoted; quoting = 1 }
    }

    line ~ /<\/section>/ {
      if (isname && !why) bad("the word in passage " id " needs <p class=\"why\" data-kind=\"stated\"> or \"inferred\"")
      inside = isname = 0
    }
    END { finish_chapter(); for (id in seen) print id >>(out "/ids") }
  ' "$@"
  awk -F '\t' -v out="$work" '
    FILENAME == out "/words" { known[$1]; next }
    !($1 in known) { print $2 ": <dfn data-word=\"" $1 "\"> is not explained by any passage with data-word" >>(out "/errors") }
  ' "$work/words" "$work/uses"
}

# What Git knows about each source, for its own commit and for today's:
#   blobs  commit path hash     lines  commit path count     hunks  commit path old-start old-count new-count
ask_git() {
  : >"$work/lines"; : >"$work/hunks"
  awk -F '\t' '$4 != "" && !(($3, $4) in seen) { seen[$3, $4]; print $3 "\t" $4 }' "$work/sources" >"$work/pairs"
  cut -f 2 "$work/pairs" | sort -u >"$work/paths"
  awk -v now="$now" '{ print now "\t" $0 }' "$work/paths" | cat "$work/pairs" - >"$work/wanted"
  awk -F '\t' '{ print $1 ":" $2 }' "$work/wanted" | git cat-file --batch-check >"$work/found" ||
    stop "Git could not read the sources"
  awk -F '\t' -v found="$work/found" '{ getline answer <found; split(answer, a, " "); print $1 "\t" $2 "\t" (answer ~ / blob [0-9]+$/ ? a[1] : "missing") }' \
    "$work/wanted" >"$work/blobs"
  # A commit named on its own, such as one that introduced a word.
  awk -F '\t' '$4 == "" { print $3 }' "$work/sources" | sort -u >"$work/commits"
  sed 's/$/^{commit}/' "$work/commits" | git cat-file --batch-check >"$work/found" || stop "Git could not read the commits"
  awk -v found="$work/found" '{ getline answer <found; if (answer ~ / commit [0-9]+$/) print }' "$work/commits" >"$work/commits.known"

  cut -f 1 "$work/wanted" | sort -u >"$work/from"
  while IFS= read -r commit; do
    git cat-file -e "$commit^{commit}" 2>/dev/null || continue
    set --
    while IFS= read -r path; do set -- "$@" "$path"; done <<PATHS
$(awk -F '\t' -v c="$commit" '$1 == c { print $2 }' "$work/wanted")
PATHS
    # Exit 1 only says that no file has a line to count. Some builds of Git refuse an empty pattern, and
    # without -G a person's grep.patternType could make ^ a plain character.
    git_plain grep --no-color -c -I -G '^' "$commit" -- "$@" >"$work/counts" || [ $? -eq 1 ] || stop "Git could not count lines"
    awk -v c="$commit" '{ line = substr($0, length(c) + 2); at = length(line); while (substr(line, at, 1) != ":") at--
      print c "\t" substr(line, 1, at - 1) "\t" substr(line, at + 1) }' "$work/counts" >>"$work/lines"
    [ "$commit" != "$now" ] || continue
    git_plain diff -U0 --inter-hunk-context=0 --no-relative --no-renames --no-color --no-ext-diff --no-textconv --src-prefix=a/ --dst-prefix=b/ \
      "$commit" "$now" -- "$@" >"$work/diff" || stop "Git could not compare $commit"
    # The counts say where a hunk ends: a removed line may itself read like a header.
    awk -v c="$commit" '
      old > 0 || new > 0 { if (/^-/) old--; else if (/^\+/) new--; next }
      /^--- / { path = substr($0, 7); sub(/\t$/, "", path) }
      /^@@ / {
        split($2, a, ","); split($3, b, ",")
        start = substr(a[1], 2) + 0; old = a[2] == "" ? 1 : a[2] + 0; new = b[2] == "" ? 1 : b[2] + 0
        print c "\t" path "\t" start "\t" old "\t" new
      }' "$work/diff" >>"$work/hunks"
  done <"$work/from"
}

# judged  chapter id state why   source by source, where state is ok, out or broken; for ok, why is
#         the lines as they are numbered today. broken means never right, not even when written.
judge() {
  ask_git
  awk -F '\t' -v OFS='\t' -v now="$now" -v dir="$work/" '
    FILENAME == dir "blobs" { blob[$1, $2] = $3; next }
    FILENAME == dir "lines" { count[$1, $2] = $3; next }
    FILENAME == dir "commits.known" { known[$1]; next }
    FILENAME == dir "hunks" { n = ++hunks[$1, $2]; start[$1, $2, n] = $3; old[$1, $2, n] = $4; new[$1, $2, n] = $5; next }
    $4 == "" { if ($3 in known) print $1, $2, "ok", ""; else print $1, $2, "broken", "commit " $3 " is not in this repository"; next }
    {
      key = $3 SUBSEP $4; today = now SUBSEP $4; name = $4 ":" $5 "-" $6; state = ""
      if (!(key in blob) || blob[key] == "missing") { print $1, $2, "broken", $4 " is not a file at commit " substr($3, 1, 9); next }
      if (!(key in count) || $6 > count[key]) { print $1, $2, "broken", name " cannot be read as lines of text at commit " substr($3, 1, 9); next }
      if (blob[today] == "missing") { print $1, $2, "out", $4 " is gone"; next }
      shift = 0
      if (blob[key] != blob[today]) {
        if (!hunks[key]) { print $1, $2, "out", $4 " changed in a way Git does not show"; next }
        for (i = 1; i <= hunks[key]; i++) {
          s = start[key, i]; o = old[key, i]
          # A hunk that removes nothing sits after line s, so it is inside only between two of the lines.
          if (o == 0 ? (s >= $5 && s < $6) : (s <= $6 && s + o - 1 >= $5)) state = "out"
          else if (s < $5) shift += new[key, i] - o
        }
      }
      if (state) print $1, $2, state, name " changed"
      else print $1, $2, "ok", $4 ":" ($5 + shift) "-" ($6 + shift), $3, $5 "-" $6
    }
  ' "$work/blobs" "$work/lines" "$work/commits.known" "$work/hunks" "$work/sources" >"$work/judged"
  awk -F '\t' '$3 != "ok" && !(($1, $2) in seen) { seen[$1, $2]; print $1 "\t" $2 "\t" $4 }' "$work/judged" >"$work/out"
  total=$(awk 'END { print NR }' "$work/passages")
  out=$(awk 'END { print NR }' "$work/out")
}

refuse_errors() {
  [ -s "$work/errors" ] || return 0
  cat "$work/errors" >&2
  echo "book: mend the lines above, then run this again" >&2
  exit 1
}

# Files each quoted source once from Git, so a chapter is filled and checked against the same text.
read_quoted() {
  : >"$work/texts"; number=0
  awk -F '\t' '!(($3, $4) in seen) { seen[$3, $4]; print $3 "\t" $4 }' "$work/quotes" >"$work/quoted.pairs"
  while IFS=$tab read -r commit path; do
    number=$((number + 1))
    git show "$commit:$path" >"$work/text.$number" 2>/dev/null || stop "Git could not read $path"
    printf '%s\t%s\t%s\n' "$commit" "$path" "$work/text.$number" >>"$work/texts"
  done <"$work/quoted.pairs"
}

# Writes today's commit for "new", and the real lines into each empty quote. The chapter is written
# only when that changes it. BINMODE is for the awk of Git Bash, which otherwise drops each CR it reads.
fill() {
  read_quoted
  for file in "$book"/chapters/*.html; do
    awk -v BINMODE=3 -v now="$now" -v name="${file##*/}" -v quotes="$work/quotes" -v texts="$work/texts" '
      function safe(text) { gsub(/&/, "\\&amp;", text); gsub(/</, "\\&lt;", text); gsub(/>/, "\\&gt;", text); return text }
      BEGIN {
        while ((getline line <texts) > 0) { split(line, a, "\t"); text[a[1], a[2]] = a[3] }
        while ((getline line <quotes) > 0) { split(line, a, "\t"); if (a[1] == name) { n++; at[n] = text[a[3], a[4]]; first[n] = a[5]; last[n] = a[6] } }
      }
      # The line ends of a chapter stay as they are, or an update would edit every chapter of a CRLF book.
      { cr = sub(/\r$/, "") ? "\r" : "" }
      /<section / { sub(/ data-commit="new"/, " data-commit=\"" now "\"") }
      /<pre[^>]* data-quote=/ {
        q++
        if (/><\/pre>/) {
          here = index($0, "></pre>"); printf "%s", substr($0, 1, here)
          rest = substr($0, here + 1); number = 0
          while ((getline line <at[q]) > 0) if (++number >= first[q] && number <= last[q]) {
            # A browser drops a line end right after <pre>, so a quote that starts empty gets one more.
            sub(/\r$/, "", line); printf "%s%s", (number > first[q] || line == "" ? cr "\n" : ""), safe(line)
          }
          close(at[q]); print rest cr; next
        }
      }
      { print $0 cr }
    ' "$file" >"$work/filled"
    cmp -s "$file" "$work/filled" || cat "$work/filled" >"$file"
  done
}

check_quotes() {
  read_quoted
  awk -F '\t' -v texts="$work/texts" '
    BEGIN { while ((getline line <texts) > 0) { split(line, a, "\t"); text[a[1], a[2]] = a[3] } }
    {
      file = text[$3, $4]; number = 0; same = 1
      while ((getline line <file) > 0) if (++number >= $5 && number <= $6) {
        sub(/\r$/, "", line)
        if ((getline shown <$7) <= 0 || shown != line) same = 0
      }
      if ((getline shown <$7) > 0) same = 0
      close(file); close($7)
      if (!same) print $1 ": passage " $2 " shows other text than " $4 ":" $5 "-" $6 ". Empty its <pre> and build again"
    }' "$work/quotes" >>"$work/errors"
}

# The words of the page: what the reader sees of the state of the book, for index.html and for a
# chapter opened alone.
write_data() {
  repo=$(git config --get remote.origin.url 2>/dev/null | sed -n 's#\.git/*$##; s#^.*github\.com[:/]\([A-Za-z0-9._-]*/[A-Za-z0-9._-]*\)$#\1#p')
  edited=$(edited_files | awk 'END { print NR }')
  {
    BOOK_TITLE=$(setting title) awk -F '\t' -v repo="$repo" -v now="$now" -v edited="$edited" \
      -v date="$(git show -s --format=%cd --date=short "$now")" -v dir="$work/" '
      # Not gsub: awks differ in how many backslashes its replacement text leaves.
      function put(s, old, new,   at, done) {
        while ((at = index(s, old))) { done = done substr(s, 1, at - 1) new; s = substr(s, at + 1) }
        return done s
      }
      function text(s) { return "\"" put(put(put(s, "\\", "\\\\"), "\"", "\\\""), "<", "\\u003c") "\"" }
      BEGIN {
        print "window.onboardBook = {"
        print "title: " text(ENVIRON["BOOK_TITLE"]) ", repo: " text(repo) ", commit: " text(now) ", date: " text(date) ", edited: " edited ","
        print "words: {"
      }
      FILENAME == dir "words" { print text($1) ": [" text($2) ", " text($3) "],"; next }
      FILENAME == dir "out" { old = old text($2) ": " text($3) ",\n"; next }
      $5 != "" { split($4, a, ":"); lines = $4; sub(/.*:/, "", lines); path = substr($4, 1, length($4) - length(lines) - 1)
        moved = moved text($5 " " path ":" $6) ": " text(lines) ",\n" }
      END { print "}, out: {"; printf "%s", old; print "}, today: {"; printf "%s", moved; print "}};" }
    ' "$work/words" "$work/out" "$work/judged"
  } >"$work/book-data.js"
  cat "$work/book-data.js" >"$book/book-data.js"
}

inner() { awk '/<!-- \/chapter -->/ { exit } on { print } /<!-- chapter -->/ { on = 1 }' "$1"; }

# One file with everything in it: Lavish lets a reader ask only in the file it opens, and a book of
# one file can be handed over.
write_index() {
  # The look comes with the skill, so a mended page reaches a book written before it.
  cp "$skill/assets/book.css" "$skill/assets/book.js" "$book/"
  {
    printf '<!doctype html>\n<html lang="en" data-lavish-annotate="off">\n<head>\n<meta charset="utf-8">\n'
    # Mermaid fetches pictures and styles that a diagram names, in more spellings than scan could list.
    # Nothing here may govern scripts, by default-src either: Lavish adds its own by address to a frame
    # where Safari 26 and older match no http address with 'self', and the page would lose its agent.
    # book.js holds the same rule for a chapter opened alone.
    printf '<meta http-equiv="Content-Security-Policy" content="%s">\n' "img-src data: blob:; media-src 'none'; font-src data:; style-src 'unsafe-inline'"
    printf '<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%s</title>\n<style>\n' \
      "$(setting title | sed 's/&/\&amp;/g; s/</\&lt;/g')"
    cat "$book/book.css"
    printf '</style>\n</head>\n<body>\n<main id="book">\n'
    if [ -f "$book/changes.html" ]; then inner "$book/changes.html"; fi
    for file in "$book"/chapters/*.html; do inner "$file"; done
    printf '</main>\n<script>\n'; cat "$book/book-data.js"; printf '</script>\n'
    if [ -s "$book/mermaid.min.js" ]; then printf '<script>\n'; cat "$book/mermaid.min.js"; printf '\n</script>\n'; fi
    printf '<script>\n'; cat "$book/book.js"; printf '</script>\n</body>\n</html>\n'
  } >"$work/index.html"
  cmp -s "$work/index.html" "$book/index.html" || cat "$work/index.html" >"$book/index.html"
}

refresh() { need_book; scan; refuse_errors; judge; }

make_chapters() {
  refresh
  # A source that was never right is a mistake in the chapter, not a change in the code.
  awk -F '\t' '$3 == "broken" { print $1 ": passage " $2 ": " $4 }' "$work/judged" >>"$work/errors"
  refuse_errors
  fill; scan; check_quotes; refuse_errors; judge
  # Only named, because a book is built chapter by chapter and a link may point ahead.
  awk -F '\t' -v ids="$work/ids" 'BEGIN { while ((getline id <ids) > 0) known[id] }
    !($1 in known) { print "book: " $2 ": links to #" $1 ", which is not in the book" }' "$work/links" >&2
}

refuse_unbuilt() {
  if grep -l ' data-commit="new"' "$book"/chapters/*.html >"$work/new"; then
    stop "$(sed 's/.*\///' "$work/new" | tr '\n' ' ')has passages that were never built: run book.sh build"
  fi
}

# A passage mended now, in a chapter the update did not name, would be refused by "done".
say_begun() { [ ! -s "$book/.before/affected" ] || echo "an update was begun and not finished: finish it, then run book.sh done"; }

say_state() {
  echo "commit: $(git show -s --format='%h %s' "$now")"
  echo "passages: $out of $total out of date"
  if [ "$out" -eq 0 ]; then echo "next: nothing to rewrite"
  elif [ $((out * 2)) -gt "$total" ]; then echo "next: rebuild the whole book, because more than half of its passages are out of date"
  else echo "next: rewrite the passages below"; fi
  for file in "$book"/chapters/*.html; do
    name=${file##*/}
    awk -F '\t' -v name="$name" '$1 == name { n++; text = text "\n    " $2 ": " $3 } END { print "  " (n ? "out of date  " : "current      ") name text }' "$work/out"
  done
  upto=$(setting current)
  if [ -n "$upto" ] && git cat-file -e "$upto^{commit}" 2>/dev/null; then
    echo "commits since the book was last current: $(git rev-list --count "$upto..$now")"
  fi
  say_edited
  say_begun
}

sums() { for file in "$1"/*.html; do printf '%s %s\n' "$(git hash-object --no-filters "$file")" "${file##*/}"; done; }

command=${1:-}
[ $# -eq 0 ] || shift
case $command in
start)
  hide=1
  if [ "${1:-}" = "--commit" ]; then hide=""; shift; fi
  [ -n "${1:-}" ] || stop "give the book a title: book.sh start \"The story of this project\""
  [ ! -e "$book/book.txt" ] || stop "$book already holds a book"
  mkdir -p "$book/chapters"
  printf 'title=%s\n' "$(printf '%s' "$1" | tr '\n' ' ')" >"$book/book.txt"
  printf '.read\n.before/\n' >"$book/.gitignore"
  if [ -n "$hide" ]; then
    exclude=$(git rev-parse --git-path info/exclude)
    mkdir -p "$(dirname "$exclude")"
    grep -qxF "/$book/" "$exclude" 2>/dev/null || printf '/%s/\n' "$book" >>"$exclude"
  fi
  fetch_mermaid || echo "book: Mermaid could not be fetched, so diagrams show as text until a build with the network" >&2
  git ls-tree -r -l "$now" | awk '{ bytes += $4 } END { printf "the project holds %d files, about %d thousand tokens if all of it were read\n", NR, bytes / 4000 }'
  say_edited
  echo "made $book. Write its chapters in $book/chapters, then run book.sh build"
  ;;
build)
  make_chapters
  fetch_mermaid || echo "book: Mermaid could not be fetched, so diagrams show as text" >&2
  write_data; write_index
  # The first build is current by definition: every passage was written from today's commit.
  [ -n "$(setting current)" ] || [ "$out" -ne 0 ] || set_setting current "$now"
  echo "built $book/index.html: $total passages, $out out of date"
  say_edited
  say_begun
  ;;
status) refresh; say_state ;;
update)
  need_book; refuse_unbuilt; refresh; say_state
  # A second "update" before "done" keeps the chapters held first, or an early edit would go unseen.
  # One that named no chapter had nothing to rewrite, and a passage may have been mended since.
  if [ ! -s "$book/.before/affected" ]; then
    rm -rf "$book/.before"; mkdir "$book/.before"
    cp "$book"/chapters/*.html "$book/.before/"
    : >"$book/.before/affected"
  fi
  awk -F '\t' '{ print $1 }' "$work/out" >>"$book/.before/affected"
  [ $((out * 2)) -le "$total" ] || echo all >>"$book/.before/affected"
  if [ ! -f "$book/changes.html" ]; then echo "changes page: write it"
  elif [ -f "$book/.read" ] && [ "$(cat "$book/.read")" = "$(git hash-object --no-filters "$book/changes.html")" ]; then
    echo "changes page: the reader has seen it, so write it anew"
  else echo "changes page: the reader has not seen it, so add to it"; fi
  ;;
diff)
  need_book; scan; refuse_errors
  upto=$(setting current)
  git cat-file -e "${upto:-none}^{commit}" 2>/dev/null || stop "the commit this book was current at is not here, so rebuild the book"
  git log --reverse --format='%h %s' "$upto..$now"
  set --
  awk -F '\t' '$4 != "" { print $4 }' "$work/sources" | sort -u >"$work/paths"
  while IFS= read -r path; do set -- "$@" "$path"; done <"$work/paths"
  git_plain diff --no-color --no-ext-diff --stat "$upto" "$now"
  git_plain diff --no-color --no-ext-diff "$upto" "$now" -- "$@"
  ;;
done)
  need_book
  [ -f "$book/.before/affected" ] || stop "no update was begun: run book.sh update first"
  make_chapters
  [ "$out" -eq 0 ] || { say_state; echo "book: $out passages are still out of date" >&2; exit 1; }
  sums "$book/.before" >"$work/sums.before"; sums "$book/chapters" >"$work/sums.now"
  awk 'FILENAME ~ /affected$/ { may[$1]; next } FILENAME ~ /before$/ { was[$2] = $1; next }
    { now[$2] = $1; if ($2 in was) state = was[$2] == $1 ? "untouched" : "rewritten"; else state = "new"; print state "  " $2 }
    END { for (name in was) if (!(name in now)) print "removed  " name }' \
    "$book/.before/affected" "$work/sums.before" "$work/sums.now" >"$work/report"
  awk 'FILENAME ~ /affected$/ { may[$1]; next } $1 != "untouched" && $1 != "new" && !("all" in may) && !($2 in may) { print $2 }' \
    "$book/.before/affected" "$work/report" >"$work/wrong"
  if [ -s "$work/wrong" ]; then
    while IFS= read -r name; do echo "book: $name had no passage out of date, so an update leaves it as it was. Put it back from $book/.before" >&2; done <"$work/wrong"
    exit 1
  fi
  set_setting current "$now"
  write_data; write_index
  rm -rf "$book/.before"
  cat "$work/report"
  echo "current at $(git show -s --format='%h %s' "$now")"
  ;;
open)
  need_book; refuse_unbuilt; refresh; write_data; write_index
  if [ -f "$book/changes.html" ]; then git hash-object --no-filters "$book/changes.html" >"$book/.read"; fi
  say_state
  echo "page: $top/$book/index.html"
  ;;
*) sed -n '2,/^set -eu/p' "$0" | sed '$d; s/^# \{0,1\}//'; [ "$command" = help ] || exit 2 ;;
esac
