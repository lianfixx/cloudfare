"""Pruebas sin costo de scripts/entorno_api.py: python3 -m unittest discover -s scripts -p 'test_*.py'

No leen la red ni llaman a la API: las páginas, el resultado de `cf` y las respuestas del modelo son ficticios.
Cada prueba trabaja sobre una copia temporal de los documentos del repositorio."""
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import entorno_api as ea  # noqa: E402

REPO = AQUI.parent
HOY = dt.date(2026, 12, 13)
CHANGELOG_MD = """# Changelog

## 2026-12-10

### Workers: new CPU limit option
Workers now allow configuring the CPU limit.

### Zero Trust: device posture update
Nothing about the others.

## 2026-11-20

### D1: old entry outside the window
Old.

## Dec 12, 2026 · R2 pricing update
R2 storage pricing changes.
"""


def paginas(cambio: str = "") -> dict:
    d = {url: f"# {nombre}\n\nContenido estable de {nombre}.\n" for nombre, url in ea.FUENTES.items()}
    d[ea.URL_CHANGELOG] = CHANGELOG_MD
    if cambio:
        d[ea.FUENTES["workers/platform/limits"]] += cambio
    return d


def cf_crudo(version: str = "1.0.0-beta.30", autenticado: bool = False) -> dict:
    texto = lambda n: f"Usage: cf {n} [options]\n cf v{version}"
    comandos = {n: {"codigo": 0, "texto": texto(n)} for n in ea.COMANDOS_CF}
    comandos["whoami"] = {"codigo": 0, "texto": json.dumps({"authenticated": autenticado})}
    return {"version": version, "modificado": "2026-12-01T00:00:00Z", "instalado": True, "comandos": comandos}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for rel in ["docs/configurar-entorno.md", "docs/referencia.md", "docs/bitacora.md", "CHANGELOG.md",
                    "CLAUDE.md", "ia/verificar.py"]:
            (self.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / rel, self.tmp / rel)
        self.parches = [mock.patch.object(ea, "RAIZ", self.tmp),
                        mock.patch.object(ea, "ESTADO", self.tmp / "automatizaciones" / "entorno-api.json"),
                        mock.patch.object(ea, "CHANGELOG", self.tmp / "CHANGELOG.md"),
                        mock.patch.object(ea, "BITACORA", self.tmp / "docs" / "bitacora.md"),
                        mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "GITHUB_RUN_ID": "1"})]
        for p in self.parches:
            p.start()
        self.llamadas = []

    def tearDown(self):
        for p in reversed(self.parches):
            p.stop()
        shutil.rmtree(self.tmp)

    def leer(self, rel: str) -> str:
        return (self.tmp / rel).read_text(encoding="utf-8")

    def corrida(self, version="1.0.0-beta.30", pags=None, seco=False, max_usd=0.5, respuestas=None, cf=None):
        pags = pags or paginas()
        respuestas = list(respuestas or [])

        def llamar_falso(modelo, sistema, usuario, esquema):
            self.llamadas.append(modelo)
            r = respuestas.pop(0)
            if isinstance(r, Exception):
                raise r
            datos, (ent, sal) = r
            return datos, {"modelo": modelo, "entrada": ent, "salida": sal, "costo_usd": ea.costo(modelo, ent, sal)}

        est, cambios = ea.correr(seco, max_usd, cf or cf_crudo(version), obtener_fn=lambda u: pags[u], hoy=HOY,
                                 llamar_fn=llamar_falso)
        msg = self.tmp / "mensaje.txt"
        hay = False if seco else ea.guardar(est, cambios, str(msg))
        return est, cambios, hay

    def sembrar_base(self, version="1.0.0-beta.30"):
        """Estado previo como si la última revisión hubiera dejado todo al día con estas mismas fuentes."""
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            ed = [{"archivo": "docs/referencia.md", "buscar": "Verificado el 12-nov-2026",
                   "reemplazar": "Verificado el 6-dic-2026"}]
            est, _, _ = self.corrida(version, respuestas=[(self.docs_resp(ed), (1000, 500))])
        self.assertEqual(est["estado"], "ok", est.get("motivo"))
        self.llamadas.clear()

    @staticmethod
    def docs_resp(ediciones, quitar=(), agregar=()):
        return {"ediciones": ediciones, "que_cambio": "ajustes", "pendientes_quitar": list(quitar),
                "pendientes_agregar": list(agregar), "resumen": "Resumen de prueba."}


class Changelog(unittest.TestCase):
    def test_entradas_en_ventana_y_relevantes(self):
        e = ea.entradas_changelog(CHANGELOG_MD, HOY)
        titulos = [x["titulo"] for x in e]
        self.assertIn("Workers: new CPU limit option", titulos)
        self.assertIn("Dec 12, 2026 · R2 pricing update", titulos)
        self.assertNotIn("Zero Trust: device posture update", titulos)  # no menciona lo que importa
        self.assertFalse(any("old entry" in t for t in titulos))         # fuera de los 8 días
        self.assertEqual([x["fecha"] for x in e if x["titulo"].startswith("Workers")], ["2026-12-10"])

    def test_sin_fechas_es_none(self):
        self.assertIsNone(ea.entradas_changelog("# Changelog\n\n## Workers update\nTexto.\n", HOY))

    def test_id_estable_aunque_cambie_el_cuerpo(self):
        a = ea.entradas_changelog(CHANGELOG_MD, HOY)
        b = ea.entradas_changelog(CHANGELOG_MD.replace("configuring the CPU limit", "setting CPU limits"), HOY)
        self.assertEqual({x["id"] for x in a}, {x["id"] for x in b})


class Decision(unittest.TestCase):
    base = {"version": "1.0.0", "fuentes": {"a": "h1"}, "changelog_vistas": ["x"], "cf_huellas": {"auth": "c"}}

    def test_nada_cambio(self):
        self.assertEqual(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, [{"id": "x"}], {"auth": "c"}, [], self.base), [])

    def test_version_fuente_changelog_cf(self):
        self.assertTrue(ea.decidir("1.0.1", "1.0.0", {"a": "h1"}, [], {"auth": "c"}, [], self.base))
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h2"}, [], {"auth": "c"}, [], self.base))
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, [{"id": "y"}], {"auth": "c"}, [], self.base))
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, None, {"auth": "c"}, [], self.base))
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, [], {"auth": "d"}, [], self.base))
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, [], {"auth": "c"}, ["whoami"], self.base))

    def test_primera_corrida_sin_base(self):
        self.assertTrue(ea.decidir("1.0.0", "1.0.0", {"a": "h1"}, [], {}, [], {}))

    def test_cf_whoami_con_sesion_es_falla(self):
        self.assertTrue(ea.revisar_cf(cf_crudo(autenticado=True))["fallas"])
        self.assertEqual(ea.revisar_cf(cf_crudo())["fallas"], [])
        with self.assertRaises(ea.ErrorFuente):
            ea.revisar_cf(None)

    def test_empaque(self):
        d = cf_crudo()
        self.assertEqual(ea.desempacar(ea.empacar(d)), d)
        self.assertIsNone(ea.desempacar("no es base64"))


class Costos(unittest.TestCase):
    def test_precios(self):
        self.assertEqual(ea.costo(ea.SONNET, 1_000_000, 0), 2.0)
        self.assertEqual(ea.costo(ea.SONNET, 0, 1_000_000), 10.0)
        self.assertEqual(ea.costo(ea.HAIKU, 100_000, 0), 0.01)
        self.assertEqual(ea.costo(ea.HAIKU, 200_000, 0), 0.1)  # tarifa de prompt largo

    def test_max_usd(self):
        self.assertEqual(ea.leer_max_usd("0.25"), 0.25)
        self.assertEqual(ea.leer_max_usd(""), 0.5)
        self.assertEqual(ea.leer_max_usd("50"), 0.5)
        self.assertEqual(ea.leer_max_usd("-1"), 0.5)


class Corridas(Base):
    def test_sin_cambios_no_llama_al_modelo(self):
        self.sembrar_base()
        est, cambios, hay = self.corrida()
        self.assertEqual(est["estado"], "sin_cambios")
        self.assertEqual(est["costo_usd"], 0.0)
        self.assertEqual(self.llamadas, [])
        self.assertTrue(hay)
        bit = self.leer("docs/bitacora.md")
        self.assertRegex(bit, r"- 2026-12-13 \| API \(tarea semanal\) \| revisión \| `cf` 1\.0\.0-beta\.30: sin cambios")
        self.assertLess(bit.index("2026-12-13 | API"), bit.index("## Pendientes"))
        cl = self.leer("CHANGELOG.md")
        self.assertRegex(cl.split("\n## ", 2)[1], r"(?m)^- Agente: \S")
        self.assertIn("IA-Actor:", self.leer("mensaje.txt"))
        self.assertEqual(json.loads(self.leer("automatizaciones/entorno-api.json"))["estado"], "sin_cambios")

    def test_no_configurado_sin_llave_y_sin_ruido(self):
        est, cambios, hay = self.corrida(version="1.0.0-rc.9")
        self.assertEqual(est["estado"], "no_configurado")
        self.assertEqual(self.llamadas, [])
        self.assertTrue(hay)
        self.assertEqual(self.leer("docs/referencia.md"), (REPO / "docs/referencia.md").read_text(encoding="utf-8"))
        self.assertEqual(self.leer("docs/bitacora.md"), (REPO / "docs/bitacora.md").read_text(encoding="utf-8"))
        self.assertEqual(est["base"], {})  # la base solo avanza cuando los documentos quedan al día
        _, _, hay2 = self.corrida(version="1.0.0-rc.9")
        self.assertFalse(hay2)  # mismo estado y motivo: no hay commit nuevo

    def test_version_nueva_actualiza_docs_con_sonnet(self):
        ed = [{"archivo": "docs/referencia.md", "buscar": "contra `cf` 1.0.0-beta.30.",
               "reemplazar": "contra `cf` 1.0.0-rc.9."},
              {"archivo": "docs/configurar-entorno.md", "buscar": "`cf` 1.0.0-beta.30 el 12-nov-2026",
               "reemplazar": "`cf` 1.0.0-rc.9 el 13-dic-2026"}]
        pend = ea.partir_bitacora(self.leer("docs/bitacora.md"))[1][2]
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, cambios, hay = self.corrida(version="1.0.0-rc.9", respuestas=[
                (self.docs_resp(ed, quitar=[pend], agregar=["Revisar CLAUDE.md: cita beta.30"]), (40_000, 3_000))])
        self.assertEqual(est["estado"], "ok", est.get("motivo"))
        self.assertEqual(self.llamadas, [ea.SONNET])  # con versión nueva no hace falta la consulta previa
        self.assertEqual(ea.version_en_docs(self.leer("docs/referencia.md")), "1.0.0-rc.9")
        self.assertEqual(sorted(est["archivos"]), sorted(ea.DOCS))
        self.assertEqual(est["costo_usd"], round((40_000 * 2 + 3_000 * 10) / 1e6, 6))
        bit = self.leer("docs/bitacora.md")
        self.assertNotIn("- " + pend + "\n", bit)
        self.assertIn("- Revisar CLAUDE.md: cita beta.30\n", bit)
        self.assertEqual(est["base"]["version"], "1.0.0-rc.9")
        # El Historial anterior queda intacto, letra por letra.
        original = (REPO / "docs/bitacora.md").read_text(encoding="utf-8")
        self.assertTrue(bit.startswith(original[: original.index("\n## Pendientes")]))

    def test_haiku_dice_que_no_importa(self):
        self.sembrar_base()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, _, _ = self.corrida(pags=paginas(cambio="\nNueva nota sin importancia.\n"),
                                     respuestas=[({"importa": False, "motivos": []}, (5_000, 100))])
        self.assertEqual(est["estado"], "ok")
        self.assertEqual(self.llamadas, [ea.HAIKU])
        self.assertGreater(est["costo_usd"], 0)
        self.assertIn("Haiku 5.5", self.leer("docs/bitacora.md"))

    def test_haiku_importa_entonces_sonnet(self):
        self.sembrar_base()
        ed = [{"archivo": "docs/referencia.md", "buscar": "10 ms de CPU por petición |",
               "reemplazar": "10 ms de CPU por petición (configurable) |"}]
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, _, _ = self.corrida(pags=paginas(cambio="\nCPU limit now configurable.\n"), respuestas=[
                ({"importa": True, "motivos": ["límite de CPU"]}, (5_000, 100)), (self.docs_resp(ed), (30_000, 2_000))])
        self.assertEqual(est["estado"], "ok", est.get("motivo"))
        self.assertEqual(self.llamadas, [ea.HAIKU, ea.SONNET])
        self.assertIn("(configurable)", self.leer("docs/referencia.md"))

    def test_seco_no_llama_ni_escribe(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, cambios, hay = self.corrida(version="1.0.0-rc.9", seco=True)
        self.assertEqual(est["estado"], "seco")
        self.assertEqual(self.llamadas, [])
        self.assertFalse((self.tmp / "automatizaciones").exists())
        self.assertGreater(est["costo_max_estimado_usd"], 0)

    def test_fuente_ilegible_es_fallo(self):
        pags = paginas()
        del pags[ea.FUENTES["cf/agents"]]

        def obtener(u):
            if u not in pags:
                raise ea.ErrorFuente("no se pudo leer cf/agents/ (curl 22)")
            return pags[u]
        est, _ = ea.correr(False, 0.5, cf_crudo(), obtener_fn=obtener, hoy=HOY, llamar_fn=None)
        self.assertEqual(est["estado"], "fallo")
        self.assertIn("cf/agents", est["motivo"])

    def test_tope_antes_de_llamar(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, _, _ = self.corrida(version="1.0.0-rc.9", max_usd=0.01)
        self.assertEqual(est["estado"], "tope")
        self.assertEqual(self.llamadas, [])
        self.assertEqual(est["costo_usd"], 0.0)

    def test_tope_por_costo_real(self):
        ed = [{"archivo": "docs/referencia.md", "buscar": "contra `cf` 1.0.0-beta.30.", "reemplazar": "contra `cf` 1.0.0-rc.9."}]
        with mock.patch.object(ea, "costo_maximo", lambda *a: 0.0), mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, _, _ = self.corrida(version="1.0.0-rc.9", max_usd=0.05, respuestas=[(self.docs_resp(ed), (100_000, 0))])
        self.assertEqual(est["estado"], "tope")
        self.assertEqual(est["costo_usd"], 0.2)
        self.assertEqual(ea.version_en_docs(self.leer("docs/referencia.md")), "1.0.0-beta.30")  # no se aplicó

    def test_error_de_api_es_fallo_con_costo(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            est, _, _ = self.corrida(version="1.0.0-rc.9", respuestas=[
                ea.ErrorAPI("respuesta cortada por max_tokens", {"modelo": ea.SONNET, "entrada": 10, "salida": 16000,
                                                                  "costo_usd": 0.16})])
        self.assertEqual(est["estado"], "fallo")
        self.assertEqual(est["costo_usd"], 0.16)


class Validacion(Base):
    def textos(self):
        return {a: self.leer(a) for a in ea.DOCS}

    def falla(self, ediciones, version="1.0.0-beta.30"):
        with self.assertRaises(ea.ErrorValidacion):
            ea.aplicar_ediciones(self.textos(), ediciones, version)

    def test_archivo_no_permitido(self):
        self.falla([{"archivo": "CLAUDE.md", "buscar": "Reglas", "reemplazar": "x"}])
        self.falla([{"archivo": "scripts/verificar-entorno.sh", "buscar": "a", "reemplazar": "b"}])

    def test_texto_no_unico_o_ausente(self):
        self.falla([{"archivo": "docs/referencia.md", "buscar": "Docs, 12-nov-2026", "reemplazar": "x"}])
        self.falla([{"archivo": "docs/referencia.md", "buscar": "no existe esto", "reemplazar": "x"}])

    def test_encabezados_intactos(self):
        self.falla([{"archivo": "docs/referencia.md", "buscar": "## Plan gratis", "reemplazar": "## Plan libre"}])

    def test_sin_secretos_ni_correos(self):
        llave = "sk-" + "ant-" + "Q7w9Zr2Lk4Tn8Vb1Xc6Md3Pf5Hs0Jy"
        self.falla([{"archivo": "docs/referencia.md", "buscar": "## Glosario\n",
                     "reemplazar": f"## Glosario\n\nclave: {llave}\n"}])
        self.falla([{"archivo": "docs/referencia.md", "buscar": "## Glosario\n",
                     "reemplazar": "## Glosario\n\nEscribe a alguien" + "@" + "correo.mx\n"}])
        self.falla([{"archivo": "docs/referencia.md", "buscar": "## Glosario\n",
                     "reemplazar": "## Glosario\n\nCuenta " + "0123456789abcdef" * 2 + "\n"}])

    def test_version_nueva_obligatoria(self):
        self.falla([], version="1.0.0-rc.9")

    def test_tamano(self):
        t = self.textos()["docs/referencia.md"]
        self.falla([{"archivo": "docs/referencia.md", "buscar": t[200:3000], "reemplazar": "x"}])

    def test_edicion_valida(self):
        nuevos, archivos = ea.aplicar_ediciones(self.textos(), [
            {"archivo": "docs/referencia.md", "buscar": "Verificado el 12-nov-2026", "reemplazar": "Verificado el 13-dic-2026"}],
            "1.0.0-beta.30")
        self.assertEqual(archivos, ["docs/referencia.md"])
        self.assertIn("13-dic-2026", nuevos["docs/referencia.md"])

    def test_bitacora_solo_agrega_y_limpia_pendientes(self):
        bit = self.leer("docs/bitacora.md")
        pend = ea.partir_bitacora(bit)[1]
        nuevo, q, a = ea.armar_bitacora(bit, "- 2026-12-13 | X | revisión | y | z", [pend[0], "no existe"],
                                        ["Nuevo | con barra", pend[1]])
        self.assertEqual((q, a), (1, 1))
        self.assertIn("- Nuevo / con barra\n", nuevo)
        self.assertEqual(ea.partir_bitacora(nuevo)[1], pend[1:] + ["Nuevo / con barra"])
        self.assertTrue(nuevo.startswith(bit[: bit.index("\n## Pendientes")].rstrip("\n") + "\n- 2026-12-13 | X"))


if __name__ == "__main__":
    unittest.main()
