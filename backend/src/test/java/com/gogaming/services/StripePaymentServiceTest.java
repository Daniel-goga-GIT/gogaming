package com.gogaming.services;

import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** GoGaming es una demo: con claves de Stripe en modo live no debe arrancar. */
class StripePaymentServiceTest {

    private StripePaymentService conClave(String clave) {
        StripePaymentService service = new StripePaymentService(null, null, null, null);
        ReflectionTestUtils.setField(service, "secretKey", clave);
        return service;
    }

    @Test
    void rechazaLasClavesDeModoLive() {
        assertThatThrownBy(() -> conClave("sk_live_123").comprobarModoTest())
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("live");
        assertThatThrownBy(() -> conClave("rk_live_123").comprobarModoTest())
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void aceptaLasClavesDeTestYLaClaveVacia() {
        assertThatCode(() -> conClave("sk_test_123").comprobarModoTest()).doesNotThrowAnyException();
        assertThatCode(() -> conClave("").comprobarModoTest()).doesNotThrowAnyException();
        assertThatCode(() -> conClave(null).comprobarModoTest()).doesNotThrowAnyException();
    }
}
