package local.jarvis.npuharness;

import java.io.DataInputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.UUID;

/** Reopen only the existing app-private challenge of the paused build006 installation. */
final class PrivateChallenge {
    private PrivateChallenge() {}

    static File directory(File platformFilesDir) throws IOException {
        // Android supplies the trusted root. Resolve its aliases before appending any child.
        Path root = platformFilesDir.toPath().toRealPath();
        Path dir = root.resolve("operator-v3");
        if (!Files.isDirectory(dir, LinkOption.NOFOLLOW_LINKS) || !dir.toRealPath().equals(dir)) {
            throw new IOException("private pilot directory unavailable or redirected");
        }
        return dir.toFile();
    }

    static String read(File platformFilesDir) throws IOException {
        Path file = directory(platformFilesDir).toPath().resolve("challenge");
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS) || !file.toRealPath().equals(file)) {
            throw new IOException("private challenge unavailable or redirected");
        }
        byte[] bytes = new byte[36];
        try (DataInputStream input = new DataInputStream(Files.newInputStream(file, LinkOption.NOFOLLOW_LINKS))) {
            input.readFully(bytes);
            if (input.read() != -1) throw new IOException("private challenge length");
        }
        String value = new String(bytes, StandardCharsets.US_ASCII);
        if (!value.matches("[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}") ||
                !UUID.fromString(value).toString().equals(value)) {
            throw new IOException("invalid private challenge");
        }
        return value;
    }
}
