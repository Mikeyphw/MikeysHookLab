package com.mikeyphw.hooklab.qa;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** Instrumentation fixture reader using APIs available on the API 36 emulator. */
final class QaFixtureInput {
    private QaFixtureInput() { }
    static String readUtf8(File file) throws IOException {
        // Files.readString was introduced on Android 36.1, despite Java 17 compilation.
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(Files.readAllBytes(file.toPath()))).toString();
    }
}
