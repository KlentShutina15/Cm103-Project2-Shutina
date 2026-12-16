#!/usr/bin/env python3
"""
Simple UDP Echo Server for testing the proxy
"""

import argparse
import socket
import struct
import time
import zlib

DATA, RESP = 0, 1
HDR = struct.Struct("!BIIH")
CRC = struct.Struct("!I")


def pack_pkt(ptype, session, seq, payload):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    body = HDR.pack(ptype, session, seq, len(payload)) + payload
    return body + CRC.pack(zlib.crc32(body))


def unpack_pkt(raw):
    if len(raw) < HDR.size + CRC.size:
        return None
    body, crc_raw = raw[: -CRC.size], raw[-CRC.size :]
    if zlib.crc32(body) != CRC.unpack(crc_raw)[0]:
        return None
    ptype, session, seq, length = HDR.unpack(body[: HDR.size])
    payload = body[HDR.size :]
    if ptype not in (DATA, RESP) or length != len(payload):
        return None
    return ptype, session, seq, payload


def run_server(port):
    """Run a simple UDP echo server"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", port))

    print(f"[SERVER] UDP Echo Server listening on port {port}")
    print("[SERVER] Will echo back all received messages with timestamp")

    sessions = {}

    try:
        while True:
            raw, addr = sock.recvfrom(65535)
            pkt = unpack_pkt(raw)
            if pkt is None:
                print("[SERVER] Dropped corrupted packet")
                continue

            ptype, sid, seq, payload = pkt
            if ptype != DATA:
                continue

            st = sessions.setdefault(
                (addr, sid), {"next_seq": 1, "buf": {}, "done": {}}
            )
            msg = payload.decode("utf-8", errors="replace")

            if seq in st["done"]:
                sock.sendto(pack_pkt(RESP, sid, seq, st["done"][seq]), addr)
                continue

            st["buf"][seq] = msg
            while st["next_seq"] in st["buf"]:
                n = st["next_seq"]
                text = st["buf"].pop(n)
                echo = f"[ECHO #{n} at {time.strftime('%Y-%m-%d %H:%M:%S')}] {text}"
                st["done"][n] = echo
                sock.sendto(pack_pkt(RESP, sid, n, echo), addr)
                print(f"[SERVER] Delivered #{n}: {text}")
                st["next_seq"] += 1
    except KeyboardInterrupt:
        print("\n[SERVER] Shutting down...")
    finally:
        sock.close()


def main():
    parser = argparse.ArgumentParser(description="Simple UDP Echo Server")
    parser.add_argument(
        "--port", type=int, default=9999, help="Port to listen on (default: 9999)"
    )
    args = parser.parse_args()
    run_server(args.port)


if __name__ == "__main__":
    main()
