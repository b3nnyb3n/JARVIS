package local.jarvis.npuharness;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class ChallengeCheck {
    private static void held(File dir, String reason) throws Exception {
        try {
            PrivateChallenge.read(dir);
            throw new AssertionError(reason);
        } catch (IOException expected) {
            System.out.println("Held " + reason);
        }
    }

    public static void main(String[] arguments) throws Exception {
        File files = new File(arguments[0]);
        File alias = new File(arguments[1]);
        File redirected = new File(arguments[2]);
        Path spool = files.toPath().resolve("operator-v3");
        Path leaf = spool.resolve("challenge");
        String id = UUID.randomUUID().toString();
        Files.createDirectory(spool);
        held(alias, "absent challenge");
        if (Files.exists(leaf)) throw new AssertionError("unexpected recreation");
        Files.write(leaf, id.getBytes(StandardCharsets.US_ASCII));
        if (!PrivateChallenge.read(files).equals(id) || !PrivateChallenge.read(alias).equals(id)) {
            throw new AssertionError("trusted directory alias");
        }
        System.out.println("Same saved UUID through real and aliased app root");
        held(redirected, "redirected operator-v3");
        Files.write(leaf, (id+"x").getBytes(StandardCharsets.US_ASCII));
        held(alias, "oversized challenge");
        Files.write(leaf, id.substring(0,20).getBytes(StandardCharsets.US_ASCII));
        held(alias, "short challenge");
        Files.write(leaf, "00000000-0000-0000-0000-000000000000".getBytes(StandardCharsets.US_ASCII));
        held(alias, "invalid UUID version");
        if (!new String(Files.readAllBytes(leaf), StandardCharsets.US_ASCII).equals("00000000-0000-0000-0000-000000000000")) {
            throw new AssertionError("invalid content overwritten");
        }
        System.out.println("Original malformed bytes preserved");
    }
}
