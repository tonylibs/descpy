package app.descpy.iconprovider;

import java.util.LinkedHashSet;
import java.util.Set;
import java.util.regex.Pattern;

final class IconRequest {
    private static final int MAX_PACKAGES = 12;
    private static final int MAX_PACKAGE_LENGTH = 255;
    private static final int MAX_ARGUMENT_LENGTH = MAX_PACKAGES * (MAX_PACKAGE_LENGTH + 1) - 1;
    private static final Pattern PACKAGE = Pattern.compile("[A-Za-z0-9_.]{1,255}");

    private IconRequest() {}

    static Set<String> parse(String argument) {
        if (argument == null || argument.length() > MAX_ARGUMENT_LENGTH) {
            throw new IllegalArgumentException("Invalid icon package list");
        }

        Set<String> packages = new LinkedHashSet<>();
        String[] parts = argument.split(",", -1);
        if (parts.length > MAX_PACKAGES) {
            throw new IllegalArgumentException("Too many icon packages");
        }
        for (String name : parts) {
            if (!PACKAGE.matcher(name).matches() || !packages.add(name)) {
                throw new IllegalArgumentException("Invalid icon package list");
            }
        }
        return packages;
    }
}
