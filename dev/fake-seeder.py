#!/usr/bin/env python3
"""A one-file torrent seeded on loopback, for torrent_stream.py's tests and the
media-torrent shell part: a real libtorrent seeder, nothing faked but the
swarm's size (one peer, no tracker - the streamer is told where it is).

    fake-seeder.py FILE [--piece KB] [--rate KB/s]
prints {"torrent": PATH, "magnet": URI, "port": N} once it is seeding, then
seeds until killed. --rate slows it, so "plays before it has it all" shows.
"""
import json
import os
import sys
import tempfile
import time
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)   # libtorrent 2.x renames, not errors
import libtorrent as lt  # noqa: E402

path = os.path.abspath(sys.argv[1])
args = sys.argv[2:]
piece = int(args[args.index("--piece") + 1]) * 1024 if "--piece" in args else 64 * 1024
rate = int(args[args.index("--rate") + 1]) * 1024 if "--rate" in args else 0

fs = lt.file_storage()
lt.add_files(fs, path)
t = lt.create_torrent(fs, piece)
lt.set_piece_hashes(t, os.path.dirname(path))
out = tempfile.mkdtemp(prefix="fake-seeder-")
tfile = os.path.join(out, os.path.basename(path) + ".torrent")
with open(tfile, "wb") as f:
    f.write(lt.bencode(t.generate()))
settings = {"listen_interfaces": "127.0.0.1:0", "enable_dht": False, "enable_lsd": False,
            "enable_upnp": False, "enable_natpmp": False, "allow_multiple_connections_per_ip": True}
if rate:
    settings["upload_rate_limit"] = rate
ses = lt.session(settings)
# libtorrent puts loopback peers in an unlimited "local" class: with no class
# filter every peer is in the global one, so --rate holds on 127.0.0.1 too
if rate:
    ses.set_peer_class_filter(lt.ip_filter())
p = lt.add_torrent_params()
p.ti = lt.torrent_info(tfile)
p.save_path = os.path.dirname(path)
h = ses.add_torrent(p)
if rate:
    h.set_upload_limit(rate)             # the torrent's own limit: applies to every peer of it
for _ in range(100):
    if h.status().is_seeding:
        break
    time.sleep(0.1)
print(json.dumps({"torrent": tfile, "magnet": lt.make_magnet_uri(lt.torrent_info(tfile)), "port": ses.listen_port()}), flush=True)
while True:
    time.sleep(1)
