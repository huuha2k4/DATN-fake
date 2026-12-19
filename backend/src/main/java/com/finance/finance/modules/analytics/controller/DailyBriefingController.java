package com.finance.finance.modules.analytics.controller;

import com.finance.finance.modules.analytics.service.DailyBriefingService;
import com.finance.finance.modules.analytics.service.DailyBriefingService.Briefing;
import com.finance.finance.modules.analytics.service.DailyBriefingService.Preferences;
import com.finance.finance.modules.user.entity.User;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/financial-briefings")
@ConditionalOnProperty(name = "app.analytics.daily-briefing-enabled", havingValue = "true")
public class DailyBriefingController {
    private final DailyBriefingService service;
    private final boolean developmentTrigger;

    public DailyBriefingController(DailyBriefingService service, Environment environment,
                                   @Value("${app.analytics.daily-briefing-development-trigger:false}") boolean trigger) {
        this.service = service;
        this.developmentTrigger = trigger && environment.acceptsProfiles(Profiles.of("demo & !prod & !production"));
    }

    public record PreferenceUpdate(@NotNull Boolean enabled, @NotNull Boolean notifyAtEight) {}
    public record PreferenceView(boolean enabled, boolean notifyAtEight, boolean developmentTrigger) {}

    @GetMapping("/today")
    public ResponseEntity<Briefing> today(@AuthenticationPrincipal User user) {
        var result = service.today(user.getId(), zone(user));
        return result == null ? ResponseEntity.noContent().cacheControl(CacheControl.noStore()).build()
                : ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(result);
    }

    @GetMapping("/preferences")
    public ResponseEntity<PreferenceView> preferences(@AuthenticationPrincipal User user) {
        return preferenceView(service.preferences(user.getId()));
    }

    @PutMapping("/preferences")
    public ResponseEntity<PreferenceView> preferences(@AuthenticationPrincipal User user,
                                                   @Valid @RequestBody PreferenceUpdate request) {
        var result = service.updatePreferences(user.getId(), new Preferences(request.enabled(), request.notifyAtEight()));
        return preferenceView(result);
    }

    @PostMapping("/development/generate")
    public ResponseEntity<Briefing> generate(@AuthenticationPrincipal User user) {
        if (!developmentTrigger) return ResponseEntity.notFound().build();
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                .body(service.generateForDevelopment(user.getId(), zone(user)));
    }

    private ResponseEntity<PreferenceView> preferenceView(Preferences preferences) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                .body(new PreferenceView(preferences.enabled(), preferences.notifyAtEight(), developmentTrigger));
    }

    @PutMapping("/{id}/dismissal")
    public ResponseEntity<Void> dismiss(@AuthenticationPrincipal User user, @PathVariable UUID id) {
        service.dismiss(user.getId(), id, zone(user));
        return ResponseEntity.noContent().build();
    }

    private static ZoneId zone(User user) {
        try {
            if (user.getTimezone() != null) return ZoneId.of(user.getTimezone());
        } catch (DateTimeException ignored) {
            // Legacy profiles may contain invalid timezone strings.
        }
        return ZoneId.of("Asia/Ho_Chi_Minh");
    }
}
