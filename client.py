import socket 
import os

BUFFER_SIZE = 4096
HOST = "0.0.0.0"
PORT = 5001
filename = "test.txt"

filesize = os.path.getsize(filename)

s = socket.socket()

s.connect((HOST, PORT))

