from dataclasses import dataclass, field

@dataclass
class Candidato:
    nome: str = ""
    email: str = ""
    telefones: list = field(default_factory=list)
    resumo: str = ""
    habilidades: list = field(default_factory=list)
    experiencias: list = field(default_factory=list)
    formacao: list = field(default_factory=list)
    idiomas: list = field(default_factory=list)