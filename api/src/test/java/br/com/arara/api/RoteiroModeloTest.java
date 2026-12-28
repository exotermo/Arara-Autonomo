package br.com.arara.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RoteiroModeloTest {
    static final String EXEMPLO = """
        video sobre equipamentos de mecânica

        Atores: Claudinho Buchecha (borracheiro)
        Voz: Alex
        Cenário: mecânica própria na frente de casa
        Problema: não alcança o parafuso da roda e tem que achar uma posição específica toda vez, com o kit que muda de ângulo resolve a dor

        Cena 1
        Cenário da oficina visto de fora e câmera se aproxima, entra na oficina e dá um zoom no Claudinho Buchecha todo torto se estressando pra tirar um parafuso
        """;

    @Test void leOExemploDoUsuario() {
        var r = RoteiroModelo.ler(EXEMPLO);
        assertTrue(r.erros().isEmpty(), r.erros().toString());
        var m = r.modelo();
        assertEquals("video sobre equipamentos de mecânica", m.titulo());
        assertEquals(1, m.atores().size());
        assertEquals("Claudinho Buchecha", m.atores().getFirst().nome());
        assertEquals("borracheiro", m.atores().getFirst().papel());
        assertEquals("Alex", m.vozes().get("*"));
        assertEquals("mecânica própria na frente de casa", m.cenario());
        assertTrue(m.problema().startsWith("não alcança o parafuso") && m.problema().endsWith("resolve a dor"));
        assertEquals(1, m.cenas().size());
        assertTrue(m.cenas().getFirst().texto().startsWith("Cenário da oficina visto de fora"), m.cenas().getFirst().texto());
    }

    @Test void variasCenasAtoresEVozesPorAtor() {
        var r = RoteiroModelo.ler("""
            Vídeo sobre organizador de cabos
            ATORES: Dudu (dono da casa); Lia (vizinha), Protagonista
            voz: dudu: pm_alex; Lia = Dora
            cenario: Sala
            Cena 1: Dudu tropeça nos cabos
            e xinga baixinho.
            Cena 2 - Lia aparece com o organizador
            """);
        assertTrue(r.erros().isEmpty(), r.erros().toString());
        var m = r.modelo();
        assertEquals(3, m.atores().size());
        assertEquals("pm_alex", m.vozes().get("dudu"));
        assertEquals("Dora", m.vozes().get("lia"));
        assertEquals(2, m.cenas().size());
        assertEquals("Dudu tropeça nos cabos e xinga baixinho.", m.cenas().get(0).texto());
        assertEquals("Lia aparece com o organizador", m.cenas().get(1).texto());
    }

    @Test void apontaOQueFalta() {
        var r = RoteiroModelo.ler("Só uma ideia solta sem estrutura nenhuma");
        assertEquals(2, r.erros().size(), r.erros().toString());   // sem atores e sem cena; o título é a primeira linha
        assertTrue(r.erros().get(0).contains("Atores") && r.erros().get(1).contains("cena"));
        assertFalse(RoteiroModelo.ler("").erros().isEmpty());
        assertFalse(RoteiroModelo.ler("x".repeat(RoteiroModelo.MAX_TEXTO + 1)).erros().isEmpty());
    }

    @Test void limitesELinhaSemRotulo() {
        var sb = new StringBuilder("Vídeo sobre teste\nAtores: A1; A2; A3; A4; A5; A6; A7; A8\n");
        for (int i = 1; i <= 15; i++) sb.append("Cena ").append(i).append(": x").append(i).append('\n');
        var m = RoteiroModelo.ler(sb.toString()).modelo();
        assertEquals(RoteiroModelo.MAX_ATORES, m.atores().size());
        assertEquals(RoteiroModelo.MAX_CENAS, m.cenas().size());
        assertEquals("camiao grande", RoteiroModelo.normalizar("Camião   GRANDE!"));
    }

    @Test void modeloEntregueSeLeSemErroDeEstrutura() {
        var r = RoteiroModelo.ler(RoteiroModelo.MODELO);
        assertTrue(r.erros().isEmpty(), r.erros().toString());
    }

    @Test void falasComNomeDoAtorEAspas() {
        var m = RoteiroModelo.ler("""
            Vídeo sobre organizador de cabos
            Atores: Obelisco o Atormentador (vilão); Lia (vizinha)
            Cenário: quarto
            Cena 1: O Obelisco encara a câmera. Obelisco: "Essa mesa é uma bagunça de cabos."
            Cena 2: Lia entra. Lia diz: "Eu resolvo isso com um organizador!" Obelisco: “Isso é um absurdo.”
            """).modelo();
        var bloqueios = new java.util.ArrayList<String>();
        var f = RoteiroModelo.falas(m, bloqueios);
        assertTrue(bloqueios.isEmpty(), bloqueios.toString());
        assertEquals(3, f.size());
        assertEquals("obelisco_o_atormentador", f.get(0).quem());
        assertEquals("Essa mesa é uma bagunça de cabos.", f.get(0).texto());
        assertEquals("lia", f.get(1).quem());
        assertEquals(2, f.get(1).cena());
        assertEquals("Isso é um absurdo.", f.get(2).texto());
    }

    @Test void falaDeQuemNaoEstaNosAtoresENumerosBloqueiam() {
        var m = RoteiroModelo.ler("""
            Vídeo sobre cabos
            Atores: Lia (vizinha)
            Cena 1: Zé: "Oi, tudo bem?" Lia: "São 3 cabos por 20 reais."
            """).modelo();
        var bloqueios = new java.util.ArrayList<String>();
        RoteiroModelo.falas(m, bloqueios);
        assertTrue(bloqueios.stream().anyMatch(b -> b.contains("não está na linha Atores")), bloqueios.toString());
        assertTrue(bloqueios.stream().anyMatch(b -> b.contains("por extenso")), bloqueios.toString());
        assertTrue(bloqueios.stream().anyMatch(b -> b.contains("preço")), bloqueios.toString());
    }

    @Test void parteDoNomeCasaComUmAtorEAmbiguidadeBloqueia() {
        var m = RoteiroModelo.ler("""
            Vídeo sobre cabos
            Atores: Dona Marlene (vizinha); Marlene Junior (filho); Zeca (primo)
            Cena 1: Zeca: "Oi pessoal." Dona Marlene: "Oi, Zeca!" Marlene: "Qual de nós?"
            """).modelo();
        var bloqueios = new java.util.ArrayList<String>();
        var f = RoteiroModelo.falas(m, bloqueios);
        assertEquals(2, f.size());
        assertEquals("zeca", f.get(0).quem());
        assertEquals("dona_marlene", f.get(1).quem());
        assertEquals(1, bloqueios.stream().filter(b -> b.contains("mais de um ator")).count(), bloqueios.toString());
    }

    @Test void leALinhaEstiloEOCabecalhoMostraCodigoELink() {
        var m = RoteiroModelo.ler("Vídeo sobre cabos\nAtores: Protagonista\nEstilo: Explicativo\nCena 1: Protagonista: \"Oi.\"").modelo();
        assertEquals("Explicativo", m.estilo());
        assertEquals("", RoteiroModelo.ler(EXEMPLO).modelo().estilo());
        String h = PomboNotificationWorker.cabecalho("SCRIPT", "8eefb4c2-e39b-4948-bf6a-6c89154274ed", "https://arara.exemplo.com.br/");
        assertTrue(h.startsWith("*🎬 Aprovar roteiro* · projeto 8eefb4c2"), h);
        assertTrue(h.contains("https://arara.exemplo.com.br/#/projeto/8eefb4c2-e39b-4948-bf6a-6c89154274ed"), h);
        assertFalse(PomboNotificationWorker.cabecalho("TOPIC", "8eefb4c2-e39b-4948-bf6a-6c89154274ed", "").contains("http"));
    }
}
