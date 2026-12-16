#!/usr/bin/env python3

"""

Simple UDP Client for testing the proxy

"""
 
import argparse

import random

import socket

import struct

import time

import zlib
 
DATA, RESP = 0, 1

HDR = struct.Struct('!BIIH')

CRC = struct.Struct('!I')
 
 
def pack_pkt(ptype, session, seq, payload):

    if isinstance(payload, str):

        payload = payload.encode('utf-8')

    body = HDR.pack(ptype, session, seq, len(payload)) + payload

    return body + CRC.pack(zlib.crc32(body))
 
 
def unpack_pkt(raw):

    if len(raw) < HDR.size + CRC.size:

        return None

    body, crc_raw = raw[:-CRC.size], raw[-CRC.size:]

    if zlib.crc32(body) != CRC.unpack(crc_raw)[0]:

        return None

    ptype, session, seq, length = HDR.unpack(body[:HDR.size])

    payload = body[HDR.size:]

    if ptype not in (DATA, RESP) or length != len(payload):

        return None

    return ptype, session, seq, payload
 
 
def run_client(server_ip, server_port, num_messages, interval, window=10,

               max_retries=20, base_timeout=1.0):

    """Run a simple UDP client that sends and receives messages asynchronously"""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    target = (server_ip, server_port)

    sid = random.getrandbits(32)
 
    inflight = {}

    ready = {}

    next_send = 1

    next_show = 1

    next_send_at = time.monotonic()

    delivered = 0

    retransmits = 0

    corrupted = 0

    rtts = []
 
    print(f"[CLIENT] Connecting to {server_ip}:{server_port}")

    print(f"[CLIENT] Will send {num_messages} messages with {interval}s interval")

    print("-" * 60)
 
    while next_show <= num_messages:

        now = time.monotonic()
 
        if next_send <= num_messages and len(inflight) < window and now >= next_send_at:

            text = f"Message #{next_send} from client at {time.strftime('%H:%M:%S')}"

            pkt = pack_pkt(DATA, sid, next_send, text)

            sock.sendto(pkt, target)

            inflight[next_send] = [pkt, now, now + base_timeout, 1]

            print(f"[CLIENT] Sent #{next_send}")

            next_send += 1

            next_send_at = now + interval

            continue
 
        for seq, item in list(inflight.items()):

            pkt, _, deadline, tries = item

            if now < deadline:

                continue

            if tries > max_retries:

                print(f"[CLIENT] Gave up on #{seq}")

                del inflight[seq]

                ready[seq] = None

                continue

            tries += 1

            delay = min(15.0, base_timeout * (2 ** (tries - 1)))

            sock.sendto(pkt, target)

            inflight[seq] = [pkt, now, now + delay, tries]

            retransmits += 1

            print(f"[CLIENT] Retransmit #{seq} (try {tries})")
 
        while next_show in ready:

            resp = ready.pop(next_show)

            if resp is not None:

                delivered += 1

                print(f"[CLIENT] In-order #{next_show}: {resp}")

            next_show += 1

        if next_show > num_messages:

            break
 
        deadlines = [v[2] for v in inflight.values()]

        if next_send <= num_messages and len(inflight) < window:

            deadlines.append(next_send_at)

        sock.settimeout(max(0.005, min(deadlines) - time.monotonic()) if deadlines else 0.05)
 
        try:

            raw, _ = sock.recvfrom(65535)

        except socket.timeout:

            continue
 
        pkt = unpack_pkt(raw)

        if pkt is None:

            corrupted += 1

            print("[CLIENT] Dropped corrupted response")

            continue
 
        ptype, resp_sid, seq, payload = pkt

        if ptype != RESP or resp_sid != sid or seq not in inflight:

            continue
 
        _, sent_at, _, _ = inflight.pop(seq)

        rtts.append((time.monotonic() - sent_at) * 1000)

        ready[seq] = payload.decode('utf-8', errors='replace')
 
    sock.close()

    avg_rtt = f"{sum(rtts)/len(rtts):.1f}ms" if rtts else "n/a"

    print("\n" + "=" * 60)

    print("[CLIENT] STATISTICS")

    print("=" * 60)

    print(f"Delivered:            {delivered}/{num_messages}")

    print(f"Retransmits:          {retransmits}")

    print(f"Corrupted dropped:    {corrupted}")

    print(f"Avg RTT:              {avg_rtt}")

    print("=" * 60)
 
 
def main():

    parser = argparse.ArgumentParser(description='Simple UDP Client')

    parser.add_argument('--server-ip', default='127.0.0.1',

                        help='Server IP address (default: 127.0.0.1)')

    parser.add_argument('--server-port', type=int, default=8888,

                        help='Server port (default: 8888 - proxy port)')

    parser.add_argument('--num-messages', type=int, default=10,

                        help='Number of messages to send (default: 10)')

    parser.add_argument('--interval', type=float, default=1.0,

                        help='Interval between messages in seconds (default: 1.0)')

    args = parser.parse_args()

    run_client(args.server_ip, args.server_port, args.num_messages, args.interval)
 
 
if __name__ == '__main__':

    main()