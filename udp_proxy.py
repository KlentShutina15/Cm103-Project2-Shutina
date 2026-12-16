#!/usr/bin/env python3
"""
UDP Proxy with configurable network impairments (loss, delay, corruption, reordering)
"""

import argparse
import random
import socket
import threading
import time


def corrupt(data):
    if not data:
        return data
    buf = bytearray(data)
    for _ in range(max(1, len(buf) // 10)):
        buf[random.randrange(len(buf))] = random.randrange(256)
    return bytes(buf)


def run_proxy(listen_port, target_ip, target_port, loss, max_delay, corruption):
    # Socket for receiving from clients
    in_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    in_sock.bind(('0.0.0.0', listen_port))

    # Socket for receiving responses from target
    out_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    out_sock.bind(('0.0.0.0', 0))  # Bind to any available port

    # Dictionary to track client sessions: {(client_ip, client_port): last_seen_time}
    sessions = {}
    lock = threading.Lock()

    def send_raw(sock, data, addr):
        sock.sendto(data, addr)

    def handle(data, dst, to_target):
        # Simulate packet loss
        if random.random() < loss:
            return
        # Simulate corruption
        if random.random() < corruption:
            data = corrupt(data)
        # Simulate delay (with potential reordering)
        delay = random.uniform(0, max_delay) if max_delay > 0 else 0
        target_sock = out_sock if to_target else in_sock
        if delay > 0:
            threading.Timer(delay, send_raw, args=(target_sock, data, dst)).start()
        else:
            send_raw(target_sock, data, dst)

    def c2t():
        """Handle packets from clients to target"""
        while True:
            data, addr = in_sock.recvfrom(65535)
            # Register session
            with lock:
                sessions[addr] = time.monotonic()
            # Apply impairments and forward to target
            handle(data, (target_ip, target_port), True)

    def t2c():
        """Handle responses from target back to clients"""
        while True:
            data, _ = out_sock.recvfrom(65535)
            # Find the most recent client session to send response to
            with lock:
                if not sessions:
                    continue
                # Get most recent client
                client_addr = max(sessions.items(), key=lambda x: x[1])[0]
            # Apply impairments and forward to client
            handle(data, client_addr, False)

    # Start thread for client->target
    threading.Thread(target=c2t, daemon=True).start()
    # Start thread for target->client
    threading.Thread(target=t2c, daemon=True).start()
    print(f"[PROXY] Listening on port {listen_port} -> {target_ip}:{target_port}")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[PROXY] Shutting down...")
    finally:
        in_sock.close()
        out_sock.close()


def main():
    parser = argparse.ArgumentParser(description='UDP Proxy with Network Impairments')
    parser.add_argument('--target-ip', required=True, help='Target server IP address')
    parser.add_argument('--target-port', type=int, required=True, help='Target server port')
    parser.add_argument('--listen-port', type=int, default=8888, help='Proxy listen port (default: 8888)')
    parser.add_argument('--loss', type=float, default=0.0, help='Packet loss probability (0.0-1.0, e.g., 0.05 for 5%%)')
    parser.add_argument('--delay', type=float, default=0.0, help='Maximum delay in seconds (e.g., 5.0 for 0-5s random delay)')
    parser.add_argument('--corruption', type=float, default=0.0, help='Corruption probability (0.0-1.0, e.g., 0.05 for 5%%)')

    args = parser.parse_args()

    # Validate arguments
    if not (0.0 <= args.loss <= 1.0):
        parser.error("Loss rate must be between 0.0 and 1.0")
    if not (0.0 <= args.corruption <= 1.0):
        parser.error("Corruption rate must be between 0.0 and 1.0")
    if args.delay < 0:
        parser.error("Delay must be non-negative")

    run_proxy(args.listen_port, args.target_ip, args.target_port,
              args.loss, args.delay, args.corruption)


if __name__ == '__main__':
    main()


