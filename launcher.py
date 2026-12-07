import errno
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from waitress import create_server

from app import create_app


HOST = "127.0.0.1"
PORT = 5000
TEMPO_LIMITE_INICIALIZACAO = 20


def aguardar_aplicativo(stop_event, url):
    limite = time.monotonic() + TEMPO_LIMITE_INICIALIZACAO
    while not stop_event.is_set() and time.monotonic() < limite:
        try:
            with urllib.request.urlopen(url, timeout=1) as resposta:
                if resposta.status == 200:
                    try:
                        navegador_aberto = webbrowser.open_new_tab(url)
                    except (webbrowser.Error, OSError):
                        navegador_aberto = False
                    if navegador_aberto:
                        print(f"Navegador aberto em {url}.", flush=True)
                    else:
                        print(
                            "Não foi possível abrir o navegador automaticamente. "
                            f"Acesse {url} manualmente.",
                            flush=True,
                        )
                    return
                print(f"O sistema respondeu com o código HTTP {resposta.status}.", flush=True)
                return
        except urllib.error.HTTPError as erro:
            print(f"O sistema respondeu com o código HTTP {erro.code}.", flush=True)
            return
        except (urllib.error.URLError, TimeoutError, OSError):
            stop_event.wait(0.25)

    if not stop_event.is_set():
        print(
            "O servidor iniciou, mas não respondeu a tempo. O navegador não foi aberto.",
            flush=True,
        )


def aguardar_fechamento_console(port):
    print(f"Sistema ativo em {HOST}:{port}.", flush=True)
    print("Fechar a aba do navegador não encerra o sistema.", flush=True)
    print("Pressione Ctrl+C nesta janela para encerrar.", flush=True)


def mostrar_erro_banco(erro):
    print("Não foi possível abrir ou inicializar o banco de dados do sistema.", flush=True)
    print("Confira se o arquivo não está bloqueado e se há espaço disponível.", flush=True)
    print(f"Detalhes: {erro}", flush=True)


def aguardar_enter():
    try:
        input("Pressione Enter para fechar esta janela.")
    except (EOFError, KeyboardInterrupt):
        pass


def main():
    try:
        port = int(os.environ.get("ESTOQUE_PORT", PORT))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        print("A porta configurada em ESTOQUE_PORT é inválida.", flush=True)
        aguardar_enter()
        return 1

    url = f"http://{HOST}:{port}/"
    try:
        application = create_app()
        print(f"Banco de dados: {application.config['DATABASE']}", flush=True)
    except Exception as erro:
        mostrar_erro_banco(erro)
        aguardar_enter()
        return 1

    try:
        server = create_server(application, host=HOST, port=port, threads=4)
    except OSError as erro:
        if erro.errno == errno.EADDRINUSE or getattr(erro, "winerror", None) in (10048, 10013):
            print(
                f"A porta {port} já está em uso ou indisponível. Feche outro serviço local e tente novamente.",
                flush=True,
            )
        else:
            print(f"Não foi possível iniciar o servidor local: {erro}", flush=True)
        aguardar_enter()
        return 1
    except Exception as erro:
        print(f"Não foi possível iniciar o servidor local: {erro}", flush=True)
        aguardar_enter()
        return 1

    stop_event = threading.Event()
    browser_thread = threading.Thread(
        target=aguardar_aplicativo,
        args=(stop_event, url),
        name="abrir-navegador",
        daemon=True,
    )
    browser_thread.start()
    aguardar_fechamento_console(port)
    try:
        server.run()
    finally:
        print("Encerrando o sistema...", flush=True)
        stop_event.set()
        server.close()
        browser_thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
