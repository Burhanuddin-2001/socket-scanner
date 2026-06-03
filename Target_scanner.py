import socket
import selectors
import heapq
import time
import sys
import ipaddress

def ports_input(port)-> list[int]:

    p=port.strip().lower()

    if p=="a":

        print(f"{"*"*10} Select the Mode {"*"*10}")
        print("1. Scan for well-known ports Port 1 to Port 1023")
        print("2. Scan for all ports Technically present Port 1 to Port 65536")
        mode=input("Enter your Choice: ")
        if mode.isdigit() and int(mode)==1:

            #scan for well known ports
            return list(range(1,1024))
        
        if mode.isdigit() and int(mode)==2:
            #Scan for all 65,536 ports
            return list(range(1,65536)) #0 is a reserved port, 1-65535
        
        else:
            print("Wrong Choice")
            sys.exit(1)
    
    result=set()

    for part in port.split(","):
        part=part.strip()

        #range support 
        if '-' in part:
            start,end=part.split('-')

            if not (start.isdigit() and end.isdigit()):
                raise ValueError(f"Invalid range {part}")
            
            start=int(start)
            end=int(end)

            if start>end:
                raise ValueError(f"Invalid range {part}")
            
            result.update(range(start,end+1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid part: {part} ")
            
            result.add(int(part))
    
    return sorted(result)

class TargetScanner:

    def __init__(self,ip):
        self.ip=ip
        self.sel=selectors.DefaultSelector() #instantiating selectors object

    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.sel.close()

    #blocking socket code where each process individually and is prone to firewall drop.
    def check_ports(self,port=80):
        self.port=port

        #create a socket
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:

            #Set a timeout for firewall
            s.settimeout(1.5)

            #try connecting
            result=s.connect_ex((self.ip,self.port))

            if result==0:
                return True
            else:
                return False

    def run_async_scan(self,port_list, batch_size=400):

        #to solve the hardlimit of windows select module of 512 we are processing ports in batches.
        for i in range(0, len(port_list), batch_size):
            batch = port_list[i:i + batch_size]

            #min-heap to track expiring sockets
            min_heap=[]

            #run through the port list one by one
            for port in batch:

                #create a specific socket for the port communication
                sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)

                #set the socket to non-blocking set
                sock.setblocking(False)

                #call the connection to the port in hand
                return_os_code=sock.connect_ex((self.ip,port))

                #register the socket we created above
                self.sel.register(sock,selectors.EVENT_WRITE,data={"Port":port,"Start Time":time.time()})

                details_socket=(time.time()+7.5,sock)
                heapq.heappush(min_heap,details_socket)

            while self.sel.get_map():
                #sleep for shortest time
                if min_heap:
                    shortest_time,socket_current=min_heap[0]
                else:
                    break

                wait_time=max(0,shortest_time-time.time())

                #run an event loop to catch any development from any socket call
                events=self.sel.select(timeout=wait_time)

                for key,mask in events:

                    #check which OS level error code is returned, 0 = success, everythings else means the connection failed
                    try:
                        error= key.fileobj.getsockopt(socket.SOL_SOCKET,socket.SO_ERROR)

                        if error == 0:
                            print(f"Port {key.data['Port']} is Open.")
                        # else:
                        #     print(f"Port {key.data['Port']} is Close.")
                
                    finally:
                        self.sel.unregister(key.fileobj)
                        key.fileobj.close()

                while min_heap:
                    deadline, sock = heapq.heappop(min_heap)

                    if sock.fileno() == -1:
                        continue  # already handled earlier

                    if deadline > time.time():
                        # not expired yet → put it back and stop
                        heapq.heappush(min_heap, (deadline, sock))
                        break

                    # expired and still active → kill it
                    self.sel.unregister(sock)
                    sock.close()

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
        ports=ports_input(port)

        print(f"\nScanning {ip} — {len(ports)} port(s)...\n")
        #create an object
        ts=TargetScanner(ip)

        #calling the async scan function
        ts.run_async_scan(ports)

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