package br.com.arara.api;

import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.util.List;

/**
 * Endereço de webhook seguro: a API roda ao lado do banco, do Pombo e de outros serviços locais, então um webhook que aceitasse
 * qualquer endereço serviria para a pessoa mandar a API chamar a rede interna (SSRF). Só HTTPS, sem credenciais na URL, e só IP público.
 */
final class UrlSegura {
    private UrlSegura() {}

    record Destino(URI uri, String host, int porta, List<InetAddress> ips, boolean tls) {}

    /** Valida e resolve. {@code permitirLocal} só para desenvolvimento (ARARA_WEBHOOK_PERMITIR_LOCAL): libera http e IP interno. */
    static Destino resolver(String url, boolean permitirLocal) {
        URI u;
        try { u = URI.create(url.strip()); } catch (IllegalArgumentException e) { throw new IllegalArgumentException("Endereço inválido"); }
        String esquema = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
        boolean tls = esquema.equals("https");
        if (!tls && !(permitirLocal && esquema.equals("http"))) throw new IllegalArgumentException("O endereço precisa ser HTTPS");
        if (u.getHost() == null || u.getHost().isBlank()) throw new IllegalArgumentException("Endereço sem servidor");
        if (u.getUserInfo() != null) throw new IllegalArgumentException("Não coloque usuário e senha no endereço");
        if (u.getFragment() != null) throw new IllegalArgumentException("Endereço inválido");
        int porta = u.getPort() == -1 ? (tls ? 443 : 80) : u.getPort();
        if (porta < 1 || porta > 65535) throw new IllegalArgumentException("Porta inválida");
        InetAddress[] ips;
        try { ips = InetAddress.getAllByName(u.getHost()); } catch (UnknownHostException e) { throw new IllegalArgumentException("Não consegui encontrar esse servidor"); }
        if (!permitirLocal) for (InetAddress ip : ips) if (!publico(ip)) throw new IllegalArgumentException("Esse endereço aponta para uma rede interna; use um endereço público");
        return new Destino(u, u.getHost(), porta, List.of(ips), tls);
    }

    /** Falso para loopback, "qualquer", rede privada, link-local (inclui 169.254.169.254 dos metadados de nuvem), multicast, CGNAT, IPv6 local único e faixas reservadas. */
    static boolean publico(InetAddress ip) {
        if (ip.isAnyLocalAddress() || ip.isLoopbackAddress() || ip.isLinkLocalAddress() || ip.isSiteLocalAddress() || ip.isMulticastAddress()) return false;
        byte[] b = ip.getAddress();
        if (b.length == 4) {
            int a = b[0] & 0xff, c = b[1] & 0xff;
            if (a == 0 || a >= 240) return false;                       // 0.0.0.0/8 e reservado/broadcast
            if (a == 100 && c >= 64 && c <= 127) return false;          // CGNAT 100.64.0.0/10
            if (a == 192 && c == 0 && (b[2] & 0xff) == 0) return false; // 192.0.0.0/24
            if (a == 198 && (c == 18 || c == 19)) return false;         // 198.18.0.0/15 (testes de rede)
            return true;
        }
        int p = b[0] & 0xfe;
        if (p == 0xfc) return false;                                      // fc00::/7 (local único)
        if (b[0] == 0x20 && b[1] == 0x01 && b[2] == 0x0d && b[3] == (byte) 0xb8) return false;   // 2001:db8::/32 (documentação)
        return true;
    }
}
