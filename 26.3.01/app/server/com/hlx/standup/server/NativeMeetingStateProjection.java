package com.hlx.standup.server;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

/** Recognize previously stored state keys for ACL reconciliation. No writes. */
final class NativeMeetingStateProjection {
    static final String CATEGORY = "MEETING_STATE";
    private NativeMeetingStateProjection() {}
    static String stateKey(String profile, String meeting) {
        try {
            var bytes=(MeetingMachine.key(profile)+":"+MeetingMachine.key(meeting)).getBytes(StandardCharsets.UTF_8);
            return "STATE-"+HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch(NoSuchAlgorithmException e) { throw new IllegalStateException("SHA-256 unavailable",e); }
    }

}
