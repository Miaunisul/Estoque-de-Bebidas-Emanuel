import errno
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
URL = f"http://{HOST}:{PORT}/"
TEMPO_LIMITE_INICIALIZACAO = 20


def aguardar_aplicativo(stop_event):
    limite = time.monotonic() + TEMPO_LIMITE_INICIALIZACAO
    while not stop_event.is_set() and time.monotonic() < limite:
        try:
            with urllib.request.urlopen(URL, timeout=1) as resposta:
                if resposta.status == 200:
                    if not webbrowser.open_new_tab(URL):
                        print(
                            "Não foi possível abrir o navegador automaticamente. "
                            f"Acesse {URL} manualmente."
                        )
                    return
                print(f"O sistema respondeu com o código HTTP {resposta.status}.")
                return
        except urllib.error.HTTPError as erro:
            print(f"O sistema respondeu com o código HTTP {erro.code}.")
            return
        except (urllib.error.URLError, TimeoutError, OSError):
            stop_event.wait(0.25)

    if not stop_event.is_set():
        print("O servidor iniciou, mas não respondeu a tempo. O navegador não foi aberto.")


def aguardar_fechamento_console():
    print("Sistema ativo em 127.0.0.1:5000.")
    print("Fechar a aba do navegador não encerra o sistema.")
    print("Pressione Ctrl+C nesta janela para encerrar.")


def mostrar_erro_banco(erro):
    print("Não foi possível abrir ou inicializar o banco de dados do sistema.")
    print("Confira se o arquivo não está bloqueado e se há espaço disponível.")
    print(f"Detalhes: {erro}")


def aguardar_enter():
    try:
        input("Pressione Enter para fechar esta janela.")
    except (EOFError, KeyboardInterrupt):
        pass


def main():
    try:
        application = create_app()
    except Exception as erro:
        mostrar_erro_banco(erro)
        aguardar_enter()
        return 1

    try:
        server = create_server(application, host=HOST, port=PORT, threads=4)
    except OSError as erro:
        if erro.errno == errno.EADDRINUSE or getattr(erro, "winerror", None) == 10048:
            print(
                "A porta 5000 já está em uso. Feche outra instância do Estoque de Bebidas "
                "e tente novamente."
            )
        else:
            print(f"Não foi possível iniciar o servidor local: {erro}")
        aguardar_enter()
        return 1
    except Exception as erro:
        print(f"Não foi possível iniciar o servidor local: {erro}")
        aguardar_enter()
        return 1

    stop_event = threading.Event()
    browser_thread = threading.Thread(
        target=aguardar_aplicativo,
        args=(stop_event,),
        name="abrir-navegador",
        daemon=True,
    )
    browser_thread.start()
    aguardar_fechamento_console()
    try:
        server.run()
    finally:
        print("Encerrando o sistema...")
        stop_event.set()
        server.close()
        browser_thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
