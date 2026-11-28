#!/usr/bin/env bash
# Print the failure context that sits above a job log's tail: for the first few
# distinct failure markers (a message starting with "✖ " or "not ok ") outside the
# last <budget> bytes, the lines around each, merged where they overlap and capped
# at half the budget. Prints nothing when no marker lies outside the tail.
# Usage: failure-context.sh <log> <budget-bytes>
set -u
log=${1:?log}
budget=${2:?budget}
LC_ALL=C awk -v budget="$budget" -v before=25 -v after=5 -v maxmark=6 '
  { line[NR] = $0; total += length($0) + 1; cum[NR] = total }
  END {
    # First line the tail -c window reaches (it may start mid-line).
    start = total - budget; t = 1
    while (t <= NR && cum[t] <= start) t++
    cap = int(budget / 2); marks = 0
    for (i = 1; i < t && marks < maxmark; i++) {
      msg = line[i]
      sub(/^[^\t]*\t[^\t]*\t[^ ]* /, "", msg)
      if (msg !~ /^(✖ |not ok )/ || (msg in seen)) continue
      seen[msg] = 1; marks++
      lo = i - before; if (lo < 1) lo = 1
      hi = i + after; if (hi >= t) hi = t - 1
      if (lo <= end + 1 && n > 0) { if (hi > end) end = hi }
      else { n++; from[n] = lo; end = hi }
      to[n] = end
    }
    used = 0
    for (r = 1; r <= n; r++) {
      if (r > 1) { print "..."; used += 4 }
      for (j = from[r]; j <= to[r]; j++) {
        used += length(line[j]) + 1
        if (used > cap) exit
        print line[j]
      }
    }
  }
' "$log"
