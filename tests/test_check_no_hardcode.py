"""Testes do detector de nomes de ativos (scripts/check_no_hardcode.py)."""
import importlib.util
import shutil
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "check_no_hardcode", Path(__file__).resolve().parents[1] / "scripts" / "check_no_hardcode.py"
)
chk = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(chk)


def _projeto(tmp_path: Path, arquivos: dict[str, str]) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "app").mkdir()
    (tmp_path / "etl" / "seeds").mkdir(parents=True)
    for rel, conteudo in arquivos.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo, encoding="utf-8")
    return tmp_path


def _rodar(tmp_path, arquivos, capsys):
    codigo = chk.main(_projeto(tmp_path, arquivos))
    return codigo, capsys.readouterr().out


# --- deve reprovar --------------------------------------------------------------

@pytest.mark.parametrize("conteudo", [
    'if ticker == "PETR4": pass',
    'if ticker == "petr4": pass',
    'x = "Hglg11"',
    'y = "^BVSP"',
    'z = "vale3.sa"',
    'msg = "Tesouro IPCA+ 2035"',
    'cnpj = "12.345.678/0001-90"',
    'EMISSOR = "Banco Inter"',
    'g = "Itaú Unibanco"',
    '# comentário citando PETR4 também conta',
])
def test_reprova_nomes_no_codigo(tmp_path, capsys, conteudo):
    codigo, saida = _rodar(tmp_path, {"src/engine/m.py": conteudo}, capsys)
    assert codigo == 1, saida


@pytest.mark.parametrize("pasta", ["src/data/m.py", "app/m.py", "src/qualquer/sub/m.py",
                                   "etl/10_bronze.py", "etl/lib/m.py"])
def test_cobre_src_inteiro_e_app(tmp_path, capsys, pasta):
    codigo, _ = _rodar(tmp_path, {pasta: 'a = "PETR4"'}, capsys)
    assert codigo == 1


@pytest.mark.parametrize("seed", ["etl/seeds/regras.csv", "etl/seeds/parametros.csv",
                                  "etl/seeds/regras_v2.csv"])
def test_cobre_seeds_de_regras_e_parametros(tmp_path, capsys, seed):
    linha = 'r1,4.3,x,*,"{""campo"":""ticker"",""op"":""eq"",""valor"":""petr4""}"\n'
    codigo, _ = _rodar(tmp_path, {seed: "regra_id,secao,nome,classe_alvo,condicao\n" + linha}, capsys)
    assert codigo == 1


@pytest.mark.parametrize("ausente", ["src", "app", "etl"])
def test_reprova_se_pasta_obrigatoria_sumir(tmp_path, capsys, ausente):
    raiz = _projeto(tmp_path, {})
    shutil.rmtree(raiz / ausente)
    assert chk.main(raiz) == 1
    assert "pasta obrigatória ausente" in capsys.readouterr().out


# --- não deve reprovar ------------------------------------------------------------

@pytest.mark.parametrize("conteudo", [
    'protocolo = "http2"',
    'enc = "utf8"',
    'codec = "UTF8"',
    'x = "base64"',
    'v = "uuid4"',
    'texto_original = entrada.strip()',
    'item1 = dias30 = taxa3 = nome4 = 0',
    'descricao = "taxa interna de retorno internacional"',
    'pan = bb = bv = modal = legacy = safra = 1',
    'msg = "fluxo de caixa"',
    'padrao = r"tesouro\\s+ipca\\+?\\s*(20\\d{2})"',
    'limite = params["ano_max_vencimento"]',
])
def test_nao_gera_falso_positivo(tmp_path, capsys, conteudo):
    codigo, saida = _rodar(tmp_path, {"src/parser/m.py": conteudo}, capsys)
    assert codigo == 0, saida


def test_seed_de_referencia_aceita_so_a_categoria_prevista_para_ele(tmp_path, capsys):
    codigo, saida = _rodar(tmp_path, {
        "etl/seeds/ref_emissores_aliases.csv": "# fonte: BCB\nalias,cnpj_raiz\nbanco inter,00000001\n",
        "etl/seeds/ref_benchmarks.csv": "serie,simbolo\nifix,XFIX11.SA\n"}, capsys)
    assert codigo == 0, saida


@pytest.mark.parametrize("seed, conteudo", [
    # lista de ativos com tipo digitado à mão
    ("ref_fii.csv", "codigo,tipo\nHGLG11,tijolo\n"),
    # nome de instituição num seed que não é o de apelidos
    ("ref_termos_busca.csv", "termo,expansao\nBRADESCO,\n"),
    # ticker no seed de apelidos, que só aceita instituição
    ("ref_emissores_aliases.csv", "alias,cnpj_raiz\nPETR4,00000001\n"),
    # porte digitado à mão em vez de vir do BCB
    ("ref_emissores_aliases.csv", "# fonte\nalias,cnpj_raiz,segmento\nbanco inter,00000001,S1\n"),
    # veredito por linha
    ("ref_benchmarks.csv", "simbolo,veredito\nXFIX11.SA,recomenda\n"),
])
def test_reprova_seed_de_referencia_com_lista_de_ativos_ou_julgamento(tmp_path, capsys, seed, conteudo):
    codigo, saida = _rodar(tmp_path, {f"etl/seeds/{seed}": conteudo}, capsys)
    assert codigo == 1, saida


@pytest.mark.parametrize("arquivo, conteudo", [
    ("etl/lib/m.py", 'BENCHMARK = "XFIX11.SA"'), ("etl/17_b.py", 's = "XFIX" + sufixo'), ("src/data/m.py", "# compara com o xfix"),
    ("resources/job.yml", "default: XFIX\n"), ("app/m.py", 'u = "https://x/chart/%5EBVSP?range=5d"')])
def test_simbolo_de_benchmark_so_no_seed(tmp_path, capsys, arquivo, conteudo):
    seed = {"etl/seeds/ref_benchmarks.csv": "# fonte\nbenchmark,simbolo\nproxy,XFIX11.SA\n"}
    codigo, saida = _rodar(tmp_path, {**seed, arquivo: conteudo}, capsys)
    assert codigo == 1 and arquivo in saida, saida


def test_cobre_resources(tmp_path, capsys):
    codigo, _ = _rodar(tmp_path, {"resources/job.yml": "nome: HGLG11\n"}, capsys)
    assert codigo == 1


def test_avisa_quando_nao_ha_seeds_de_regras(tmp_path, capsys):
    codigo, saida = _rodar(tmp_path, {}, capsys)
    assert codigo == 0
    assert "AVISO" in saida


def test_ignora_outros_arquivos_em_etl_seeds(tmp_path, capsys):
    codigo, saida = _rodar(tmp_path, {"etl/seeds/qualquer.csv": "ticker\nPETR4\n",
                                      "etl/seeds/sub/x.py": 'a = "PETR4"'}, capsys)
    assert codigo == 0, saida
