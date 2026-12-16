#!/usr/bin/env python3
"""
Simple UDP Client for testing the proxy
"""

import argparse
import socket
import threading
import time

def run_client(server_ip, server_port, num_messages, interval):
    """Run a simple UDP client that sends and receives messages asynchronously"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(1.0)  # Short timeout for non-blocking receive
    
    print(f"[CLIENT] Connecting to {server_ip}:{server_port}")
    print(f"[CLIENT] Will send {num_messages} messages with {interval}s interval")
    print("-" * 60)
    
    # Shared state with locks
    sent_count = 0
    received_count = 0
    corrupted_count = 0
    send_times = {}  # Track send time for each message number
    stats_lock = threading.Lock()
    running = threading.Event()
    running.set()
    
    start_time = time.time()
    
    def receive_handler():
        """Handle receiving responses in separate thread"""
        nonlocal received_count, corrupted_count
        
        while running.is_set():
            try:
                data, addr = sock.recvfrom(65535)
                receive_time = time.time()
                response = data.decode('utf-8', errors='replace')
                
                # Try to extract message number to calculate RTT
                rtt = None
                msg_num = None
                if "Message #" in response:
                    try:
                        # Extract message number from response
                        start_idx = response.index("Message #") + 9
                        end_idx = response.index(" ", start_idx)
                        msg_num = int(response[start_idx:end_idx])
                        
                        with stats_lock:
                            if msg_num in send_times:
                                rtt = (receive_time - send_times[msg_num]) * 1000
                    except (ValueError, IndexError):
                        pass
                
                # Check if response is valid or corrupted
                with stats_lock:
                    if "ECHO" in response and msg_num:
                        rtt_str = f" (RTT: {rtt:.1f}ms)" if rtt else ""
                        print(f"[CLIENT] ✓ Received valid response{rtt_str}")
                        print(f"[CLIENT]   {response}")
                        received_count += 1
                    else:
                        rtt_str = f" (RTT: {rtt:.1f}ms)" if rtt else ""
                        print(f"[CLIENT] ⚠ Received CORRUPTED response{rtt_str}")
                        print(f"[CLIENT]   {response}")
                        corrupted_count += 1
                        
            except socket.timeout:
                # No data available, continue
                continue
            except Exception as e:
                if running.is_set():
                    print(f"[CLIENT] Receive error: {e}")
    
    # Start receive thread
    receive_thread = threading.Thread(target=receive_handler, daemon=True)
    receive_thread.start()
    
    # Send messages
    try:
        for i in range(1, num_messages + 1):
            message = f"Message #{i} from client at {time.strftime('%H:%M:%S')}"
            
            try:
                # Send message
                print(f"\n[CLIENT] Sending: {message}")
                send_time = time.time()
                sock.sendto(message.encode('utf-8'), (server_ip, server_port))
                
                with stats_lock:
                    sent_count += 1
                    send_times[i] = send_time
                
                # Wait before sending next message
                if i < num_messages:
                    time.sleep(interval)
                    
            except Exception as e:
                print(f"[CLIENT] Send error: {e}")
                
    except KeyboardInterrupt:
        print("\n[CLIENT] Interrupted by user")
    
    # Wait a bit for remaining responses
    print("\n[CLIENT] Waiting for remaining responses...")
    time.sleep(2.0)
    
    # Stop receive thread
    running.clear()
    receive_thread.join(timeout=1.0)
    
    total_time = time.time() - start_time
    
    # Calculate lost count
    with stats_lock:
        lost_count = sent_count - received_count - corrupted_count
    
    # Print statistics
    print("\n" + "=" * 60)
    print("[CLIENT] STATISTICS")
    print("=" * 60)
    print(f"Total messages sent:      {sent_count}")
    print(f"Valid responses received: {received_count} ({received_count/sent_count*100:.1f}%)")
    print(f"Corrupted responses:      {corrupted_count} ({corrupted_count/sent_count*100:.1f}%)")
    print(f"Lost/Timeout:             {lost_count} ({lost_count/sent_count*100:.1f}%)")
    print(f"Total time:               {total_time:.2f}s")
    print("=" * 60)
    
    sock.close()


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
