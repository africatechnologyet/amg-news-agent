[ -s seg75/$3.ok ] || { node /tmp/r.mjs $1 $2 $PWD/seg75/$3.mp4 >seg75/$3.log 2>&1 && date +%T > seg75/$3.ok; }
