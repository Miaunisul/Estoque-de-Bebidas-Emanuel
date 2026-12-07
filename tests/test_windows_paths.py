import tempfile
import unittest
from pathlib import Path

from app import caminho_banco_padrao


class CaminhoBancoTests(unittest.TestCase):
    def test_modo_desenvolvimento_mantem_banco_na_pasta_instance(self):
        caminho = caminho_banco_padrao(r"C:\projeto\instance", executavel=False)
        self.assertEqual(Path(caminho), Path(r"C:\projeto\instance") / "estoque.sqlite3")

    def test_executavel_usa_local_app_data_independente_da_pasta_do_programa(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = caminho_banco_padrao(
                r"D:\programa\instance",
                executavel=True,
                local_app_data=pasta,
            )
            self.assertEqual(
                Path(caminho), Path(pasta) / "EstoqueDeBebidas" / "estoque.sqlite3"
            )

    def test_executavel_requer_local_app_data(self):
        with self.assertRaisesRegex(RuntimeError, "LOCALAPPDATA"):
            caminho_banco_padrao("instance", executavel=True, local_app_data="")


if __name__ == "__main__":
    unittest.main()
