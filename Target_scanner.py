import socket
import selectors
import heapq
import itertools
import time
import sys
import ipaddress

def ports_input(port)-> list[int]:

    p=port.strip().lower()

    if p=="a":

        print(f"{"*"*10} Select the Mode {"*"*10}")
        print("1. Scan for well-known ports Port 1 to Port 1023")
        print("2. Scan for all ports Technically present Port 1 to Port 65535")
        mode=input("Enter your Choice: ")
        if mode.isdigit() and int(mode)==1:

            #scan for well known ports
            return list(range(1,1024))
        
        if mode.isdigit() and int(mode)==2:
            #scan for all 65,535 ports
            return list(range(1,65536)) #0 is a reserved port, 1-65535
        
        else:
            print("Wrong Choice")
            sys.exit(1)
    
    result=set()

    for part in port.split(","):
        part=part.strip()

        #range support 
        if '-' in part:
            start,end=part.split('-',1)

            if not (start.isdigit() and end.isdigit()):
                raise ValueError(f"Invalid range {part}")
            
            start=int(start)
            end=int(end)

            if start>end:
                raise ValueError(f"Invalid range {part}")

            #This will catch OverflowError above 65535, and port 0 which is reserved raised by connect_ex()
            if start<1 or end>65535:
                raise ValueError(f"Port out of range 1-65535: {part}")

            result.update(range(start,end+1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid part: {part!r}")

            if not 1<=int(part)<=65535:
                raise ValueError(f"Port out of range 1-65535: {part}")

            result.add(int(part))
    
    return sorted(result)

class TargetScanner:

    def __init__(self,ip):
        self.ip=ip
        #Picking right version using provided ip. Solving default AF_INET and 'getaddrinfo' error
        self.family=socket.AF_INET6 if ipaddress.ip_address(ip).version==6 else socket.AF_INET
        self.sel=selectors.DefaultSelector() #instantiating selectors object

    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.sel.close()

    #blocking socket code where each process individually and is prone to firewall drop.
    def check_ports(self,port=80):
        self.port=port

        #create a socket
        with socket.socket(self.family,socket.SOCK_STREAM) as s:

            #Set a timeout for firewall
            s.settimeout(1.5)

            #try connecting
            result=s.connect_ex((self.ip,self.port))

            if result==0:
                return True
            else:
                return False

    def run_async_scan(self,port_list, batch_size=400, fast_refusal=False):

        #closed = the host answered with an error (e.g. RST)
        #filtered = no answer before the deadline
        counts={"open":0,"closed":0,"filtered":0}

        #Using sliding window because select() on Windows takes at most 512 (hardlimit).
        #a new port starts as soon as any socket ends, which fixes the bug from before holding the entire batch just for one slow port.
        pending=iter(port_list)

        #min-heap to track expiring sockets
        min_heap=[]

        #tie-breaker: with equal deadlines heapq would compare two sockets and raise TypeError
        counter=itertools.count()

        def start_next():
            port=next(pending,None)
            if port is None:
                return False

            #create a specific socket for the port communication
            sock=socket.socket(self.family,socket.SOCK_STREAM)

            #Windows retries the SYN after an RST for about 2 s; 
            #ws2ipdef.h value 9 selects TCP_NOSYNRETRIES and TCP/IP stack to disable all SYN retransmissions.
            #Trade-off: now a SYN lost on the network is also lost.
            if fast_refusal and sys.platform=="win32":
                sock.setsockopt(socket.IPPROTO_TCP,9,1)

            #set the socket to non-blocking set
            sock.setblocking(False)

            #call the connection to the port in hand
            sock.connect_ex((self.ip,port))

            #register the socket we created above
            self.sel.register(sock,selectors.EVENT_WRITE,data={"Port":port})

            #monotonic: added for benchmarking
            heapq.heappush(min_heap,(time.monotonic()+7.5,next(counter),sock))
            return True

        #fill the window
        while len(self.sel.get_map())<batch_size and start_next():
            pass

        while self.sel.get_map():
            #sleep for shortest time (the loop below keeps a live socket at the top of the heap)
            wait_time=max(0,min_heap[0][0]-time.monotonic())

            #run an event loop to catch any development from any socket call
            events=self.sel.select(timeout=wait_time)

            for key,mask in events:

                #check which OS level error code is returned, 0 = success, everythings else means the connection failed
                try:
                    error= key.fileobj.getsockopt(socket.SOL_SOCKET,socket.SO_ERROR)

                    if error == 0:
                        counts["open"]+=1
                        print(f"Port {key.data['Port']} is Open.")
                    else:
                        counts["closed"]+=1

                finally:
                    self.sel.unregister(key.fileobj)
                    key.fileobj.close()

                start_next()

            while min_heap:
                deadline, seq, sock = min_heap[0]

                if sock.fileno() == -1:
                    heapq.heappop(min_heap)
                    continue  # already handled earlier

                if deadline > time.monotonic():
                    break  # not expired yet

                # expired and still active → kill it
                heapq.heappop(min_heap)
                counts["filtered"]+=1
                self.sel.unregister(sock)
                sock.close()
                start_next()

        print(f"Summary: open={counts['open']} closed={counts['closed']} filtered={counts['filtered']}")

if __name__=="__main__":

    try:
        #user input
        ip=input("Enter the ip of target machine: ")
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            print(f"[ERROR] Invalid Ip Address: {ip}")
            input("Press ENTER to exit....")
            sys.exit(1)


        port=input("Enter the port(s) to scan: ")
        try:
            ports=ports_input(port)
        except ValueError as e:
            print(f"[ERROR] {e}")
            input("Press ENTER to exit....")
            sys.exit(1)

        fast=False
        if sys.platform=="win32":
            fast=input("Fast refusal (no SYN retry after RST, can miss ports on lossy networks) y/n [n]: ").strip().lower()=="y"

        print(f"\nScanning {ip} — {len(ports)} port(s)...\n")
        #create an object
        ts=TargetScanner(ip)

        #calling the async scan function
        ts.run_async_scan(ports, fast_refusal=fast)

        input("\nScan complete. Press Enter to exit...")  # ← keeps window open

        # for p in ports:
        #     #check the port
        #     r=ts.check_ports(p)

        #     #print result
        #     print(f"The {p} on {ip} is Open: {r}")
    except KeyboardInterrupt:
        print("\n[!] Scan interrupted by user.")
        sys.exit(0)

'''
Tested my router at 192.168.0.1 ip which has 53,80,81 ports open I have checked till 100 using 'a' option.

'''