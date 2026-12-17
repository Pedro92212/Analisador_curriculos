import banco
from modelos import Candidato

def test_salvar_e_listar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    banco.salvar(Candidato(nome="Teste", email="teste@exemplo.com"))
    linhas = banco.listar()
    assert len(linhas) == 1
    assert linhas[0][1] == "Teste"