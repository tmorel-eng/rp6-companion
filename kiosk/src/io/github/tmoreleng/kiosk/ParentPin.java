package io.github.tmoreleng.kiosk;

import java.security.*;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/** Local access gate for Companion only. The clear PIN is never stored. */
final class ParentPin {
    private static byte[] derive(String digits, byte[] salt) throws GeneralSecurityException {
        if (digits == null || !digits.matches("[0-9]{6}") || salt.length != 16)
            throw new IllegalArgumentException();
        PBEKeySpec input = new PBEKeySpec(digits.toCharArray(), salt, 210000, 256);
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(input).getEncoded();
        } finally {
            input.clearPassword();
        }
    }

    static String create(String pin) throws GeneralSecurityException {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        Base64.Encoder out = Base64.getEncoder();
        return out.encodeToString(salt) + "." + out.encodeToString(derive(pin, salt));
    }

    static boolean accepts(String record, String pin) {
        try {
            String[] parts = record.split("[.]", -1);
            Base64.Decoder in = Base64.getDecoder();
            return parts.length == 2 && MessageDigest.isEqual(in.decode(parts[1]), derive(pin, in.decode(parts[0])));
        } catch (IllegalArgumentException | GeneralSecurityException e) {
            return false;
        }
    }

    static int delay(int failures) {
        return failures < 5 ? 0 : Math.min(300, 30 << Math.min(4, failures - 5));
    }
}
