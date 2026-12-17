import sqlite3
import json
from dataclasses import asdict


def conectar():
    con = sqlite3.connect("curriculos.db")
    con.execute("""
        CREATE TABLE IF NOT EXISTS candidatos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            email TEXT,
            dados TEXT
        )
    """)
    return con


def salvar(candidato):
    con = conectar()
    existe = con.execute(
        "SELECT 1 FROM candidatos WHERE email = ?", (candidato.email,)
    ).fetchone()
    if existe and candidato.email:
        con.close()
        return False
    con.execute(
        "INSERT INTO candidatos (nome, email, dados) VALUES (?, ?, ?)",
        (candidato.nome, candidato.email, json.dumps(asdict(candidato), ensure_ascii=False)),
    )
    con.commit()
    con.close()
    return True


def listar():
    con = conectar()
    linhas = con.execute("SELECT id, nome, email FROM candidatos").fetchall()
    con.close()
    return linhas


def conectar_avaliacoes():
    con = sqlite3.connect("curriculos.db")
    con.row_factory = sqlite3.Row
    con.execute("""
        CREATE TABLE IF NOT EXISTS avaliacoes_painel (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vaga TEXT,
            vaga_texto TEXT,
            nome TEXT,
            email TEXT,
            nota INTEGER,
            pontos_fortes TEXT,
            lacunas TEXT,
            justificativa TEXT
        )
    """)
    return con


def salvar_avaliacao(vaga, vaga_texto, candidato, r):
    con = conectar_avaliacoes()
    cur = con.execute(
        "INSERT INTO avaliacoes_painel (vaga, vaga_texto, nome, email, nota, pontos_fortes, lacunas, justificativa) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (vaga, vaga_texto, candidato.nome, candidato.email, int(r["nota"]),
         json.dumps(r["pontos_fortes"], ensure_ascii=False),
         json.dumps(r["lacunas"], ensure_ascii=False),
         r["justificativa"]),
    )
    con.commit()
    novo_id = cur.lastrowid
    con.close()
    return novo_id


def listar_avaliacoes():
    con = conectar_avaliacoes()
    linhas = con.execute("SELECT * FROM avaliacoes_painel ORDER BY id DESC").fetchall()
    con.close()
    resultado = []
    for l in linhas:
        d = dict(l)
        d["pontos_fortes"] = json.loads(d["pontos_fortes"])
        d["lacunas"] = json.loads(d["lacunas"])
        resultado.append(d)
    return resultado