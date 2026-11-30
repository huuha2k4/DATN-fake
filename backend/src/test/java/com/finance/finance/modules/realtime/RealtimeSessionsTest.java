package com.finance.finance.modules.realtime;

import com.finance.finance.common.security.JwtTokenProvider.VerifiedAccess;
import org.junit.jupiter.api.Test;
import org.springframework.web.socket.WebSocketSession;

import java.time.Instant;
import java.util.UUID;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class RealtimeSessionsTest {
    @Test
    void appliesAccountAndSubscriptionLimitsAndInvalidatesLogoutSynchronously() {
        var sessions=new RealtimeSessions(mock());
        UUID user=UUID.randomUUID();
        var credential=new VerifiedAccess(user,1,Instant.now().plusSeconds(180));
        for (int i=0;i<9;i++) {
            String id="test-"+i;
            WebSocketSession socket=mock();
            when(socket.getId()).thenReturn(id);
            assertThat(sessions.open(socket)).isTrue();
            assertThat(sessions.bind(id,credential)).isEqualTo(i<8);
        }
        assertThat(sessions.subscribe("test-0","first")).isTrue();
        assertThat(sessions.subscribe("test-0","another")).isFalse();
        assertThat(sessions.unsubscribe("test-0","another")).isFalse();
        assertThat(sessions.subscribed()).hasSize(1);
        sessions.logout(user);
        assertThat(sessions.subscribed()).isEmpty();
        assertThat(sessions.stale(Instant.now())).hasSize(8);
    }

    @Test
    void boundsDecodedFramesAndRejectsWildcardOrCredentialBasedOrigins() {
        var sessions=new RealtimeSessions(mock());
        WebSocketSession socket=mock();
        when(socket.getId()).thenReturn("active");
        assertThat(sessions.open(socket)).isTrue();
        assertThat(IntStream.range(0,200).mapToObj(ignored->sessions.receive("active",true)))
                .anyMatch(accepted->!accepted);
        assertThatIllegalArgumentException().isThrownBy(()->RealtimeWebSocketConfig.checkOrigin("https://*.test"));
        assertThatIllegalArgumentException().isThrownBy(()->RealtimeWebSocketConfig.checkOrigin("https://user@web.test"));
        assertThat(RealtimeWebSocketConfig.checkOrigin("https://web.test")).isEqualTo("https://web.test");
    }
}
