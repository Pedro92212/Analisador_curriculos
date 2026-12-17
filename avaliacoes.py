import json
from banco import conectar, salvar


def _tabela(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidato_id INTEGER NOT NULL,
            vaga_titulo TEXT NOT NULL,
            vaga_texto TEXT NOT NULL,
            nota INTEGER,
            pontos_fortes TEXT,
            lacunas TEXT,
            justificativa TEXT,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (candidato_id, vaga_titulo)
        )
    """)


def id_do_candidato(candidato):
    """Salva o candidato (se for novo) e devolve o id dele no banco."""
    salvar(candidato)  # se o e-mail já existe, não duplica
    con = conectar()
    if candidato.email:
        linha = con.execute(
            "SELECT id FROM candidatos WHERE email = ?", (candidato.email,)
        ).fetchone()
    else:
        linha = con.execute(
            "SELECT id FROM candidatos ORDER BY id DESC LIMIT 1"
        ).fetchone()
    con.close()
    return linha[0]


def salvar_avaliacao(candidato_id, titulo, texto_vaga, r):
    """Guarda a nota. Reavaliar o mesmo candidato na mesma vaga substitui a anterior."""
    con = conectar()
    _tabela(con)
    cur = con.execute(
        """INSERT OR REPLACE INTO avaliacoes
           (candidato_id, vaga_titulo, vaga_texto, nota, pontos_fortes, lacunas, justificativa)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            candidato_id, titulo, texto_vaga, round(float(r["nota"])),
            json.dumps(r["pontos_fortes"], ensure_ascii=False),
            json.dumps(r["lacunas"], ensure_ascii=False),
            r["justificativa"],
        ),
    )
    con.commit()
    novo_id = cur.lastrowid
    con.close()
    return novo_id


def listar_avaliacoes():
    con = conectar()
    _tabela(con)
    linhas = con.execute("""
        SELECT a.id, c.nome, c.email, a.vaga_titulo, a.vaga_texto, a.nota,
               a.pontos_fortes, a.lacunas, a.justificativa
        FROM avaliacoes a JOIN candidatos c ON c.id = a.candidato_id
        ORDER BY a.nota DESC
    """).fetchall()
    con.close()
    return [
        {"id": i, "nome": n, "email": e, "vaga": vt, "vaga_texto": vx, "nota": nota,
         "pontos_fortes": json.loads(pf or "[]"), "lacunas": json.loads(lc or "[]"),
         "justificativa": j or ""}
        for i, n, e, vt, vx, nota, pf, lc, j in linhas
    ]
