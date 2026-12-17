from modelos import Candidato

def test_candidato_vazio():
    c = Candidato()
    assert c.nome == ""
    assert c.habilidades == []

def test_candidato_com_dados():
    dados = {"nome": "Maria", "email": "maria@exemplo.com", "habilidades": ["Python"]}
    c = Candidato(**dados)
    assert c.nome == "Maria"
    assert "Python" in c.habilidades