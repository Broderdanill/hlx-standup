package com.hlx.standup.server;

/** Validate the native identity result without normalizing or inventing a caller.
 * This is a pilot until three distinct RX sessions confirm the expansion. */
final class NativeIdentity {
    private NativeIdentity() {}
    static String validated(String login, String principal) {
        if (login == null || login.isBlank() || login.length() > 150
            || !login.equals(login.strip()) || login.indexOf('$') >= 0
            || login.chars().anyMatch(Character::isISOControl)) return null;
        if (principal != null && !login.equals(principal)) return null;
        return login;
    }
}
