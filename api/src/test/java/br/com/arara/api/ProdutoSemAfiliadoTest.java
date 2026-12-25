package br.com.arara.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProdutoSemAfiliadoTest {
    @Test void reconheceLinkDeProdutoComum() {
        assertTrue(PomboComandos.produtoSemAfiliado("https://shopee.com.br/product/1704223386/58210582561"));
        assertTrue(PomboComandos.produtoSemAfiliado("https://shopee.com.br/Mini-Game-Retro-i.1704223386.58210582561"));
        assertTrue(PomboComandos.produtoSemAfiliado("https://www.amazon.com.br/dp/B006JEHTQY"));
    }

    @Test void deixaPassarOQueJaEDeAfiliadoOuNaoEProduto() {
        assertFalse(PomboComandos.produtoSemAfiliado("https://s.shopee.com.br/40j68bdgdO"));
        assertFalse(PomboComandos.produtoSemAfiliado("https://shope.ee/abc"));
        assertFalse(PomboComandos.produtoSemAfiliado("https://www.amazon.com.br/dp/B006JEHTQY?tag=minha-20"));
        assertFalse(PomboComandos.produtoSemAfiliado("https://shopee.com.br/"));
        assertFalse(PomboComandos.produtoSemAfiliado("https://exemplo.com/product/1/2"));
        assertFalse(PomboComandos.produtoSemAfiliado("lixo"));
    }
}
