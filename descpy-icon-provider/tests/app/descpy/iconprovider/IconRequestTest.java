package app.descpy.iconprovider;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;

public final class IconRequestTest {
    private static void accepts(String input, String... expected) {
        if (!new ArrayList<>(IconRequest.parse(input)).equals(Arrays.asList(expected))) {
            throw new AssertionError("Package list did not preserve values or order");
        }
    }

    private static void rejects(String input) {
        try {
            IconRequest.parse(input);
            throw new AssertionError("Invalid input was accepted");
        } catch (IllegalArgumentException expected) {
            // This must throw, rather than silently selecting a different package.
        }
    }

    public static void main(String[] args) {
        accepts("com.example.fixture", "com.example.fixture");
        accepts("test.one,test.two", "test.one", "test.two");
        String limit = String.join("", Collections.nCopies(255, "a"));
        accepts(limit, limit);

        String[] twelve = new String[12];
        for (int i = 0; i < twelve.length; i++) {
            twelve[i] = limit.substring(0, 253) + Integer.toString(10 + i);
        }
        accepts(String.join(",", twelve), twelve);

        for (String invalid : Arrays.asList(
                null, "", ",", ",a", "a,", "a,,b", "a,a", "a,b,a", "a b",
                "app-é", "app/name", "app:name", "app+name", "app?name", "a\nb", limit + "a",
                "a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12", String.join(",", twelve) + "a")) {
            rejects(invalid);
        }
        System.out.println("IconRequest: 4 valid and 18 invalid cases passed");
    }
}
