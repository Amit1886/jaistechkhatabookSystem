import socket
for port in [8000, 8080, 8081, 8888, 9000]:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    res = s.connect_ex(('127.0.0.1', port))
    s.close()
    status = 'IN USE' if res == 0 else 'FREE'
    print(f'Port {port}: {status}')

