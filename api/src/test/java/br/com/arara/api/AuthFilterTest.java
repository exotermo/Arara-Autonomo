package br.com.arara.api;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockFilterChain;
import static org.junit.jupiter.api.Assertions.*;

class AuthFilterTest {
    @Test void rejectsMissingToken() throws Exception {
        var filter = new AuthFilter("01234567890123456789012345678901");
        var response = new MockHttpServletResponse();
        filter.doFilter(new MockHttpServletRequest(), response, new MockFilterChain());
        assertEquals(401, response.getStatus());
    }
    @Test void rejectsShortToken() { assertThrows(IllegalArgumentException.class, () -> new AuthFilter("short")); }
    @Test void healthIsExemptOnlyForGet() {
        var filter=new AuthFilter("01234567890123456789012345678901");
        assertTrue(filter.shouldNotFilter(new MockHttpServletRequest("GET","/healthz")));
        assertFalse(filter.shouldNotFilter(new MockHttpServletRequest("POST","/healthz")));
        assertFalse(filter.shouldNotFilter(new MockHttpServletRequest("GET","/api/v1/projects")));
    }
}
