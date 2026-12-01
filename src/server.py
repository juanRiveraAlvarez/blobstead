import socket
import os

class Server:

    def __init__(self, SERVER_HOST, SERVER_PORT, BUFFER_SIZE):
        self.SERVER_HOST = SERVER_HOST
        self.SERVER_PORT = SERVER_PORT
        self.BUFFER_SIZE = BUFFER_SIZE


    def run(self):
        s = socket.socket()
        s.bind((self.SERVER_HOST, self.SERVER_PORT))
        while True:
            s.listen(1)
            print(f"[INFO] Server in running in {self.SERVER_HOST}:{self.SERVER_PORT}")
            client_socket, address = s.accept() 
            print(f"[INFO] {address} is connected.")
