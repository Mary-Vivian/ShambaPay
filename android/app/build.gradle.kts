import java.io.File

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

/** Gradle property or environment variable, e.g. -PSHAMBAPAY_API_URL=… or SHAMBAPAY_API_URL=… */
fun setting(name: String): String? =
    (project.findProperty(name) as String?)?.takeIf { it.isNotBlank() } ?: System.getenv(name)?.takeIf { it.isNotBlank() }

android {
    namespace = "ke.shambapay.clerk"
    compileSdk = 36

    defaultConfig {
        applicationId = "ke.shambapay.clerk"
        minSdk = 26
        targetSdk = 36
        // CI passes the run number so every uploaded build has a higher version code.
        versionCode = setting("VERSION_CODE")?.toIntOrNull() ?: 1
        versionName = setting("VERSION_NAME") ?: "0.2.0"
        // Emulator alias for the host machine's localhost. Change on the login screen for a real server.
        buildConfigField("String", "DEFAULT_API_URL", "\"http://10.0.2.2:8000/api/v1/\"")
        // Crash reports go to Sentry only when a DSN is supplied at build time.
        buildConfigField("String", "SENTRY_DSN", "\"${setting("SHAMBAPAY_SENTRY_DSN") ?: ""}\"")
    }

    // Release signing comes from the environment (CI secrets) or ~/.gradle/gradle.properties,
    // never from the repository. Without it, assembleRelease still builds, unsigned.
    val keystore = setting("SHAMBAPAY_KEYSTORE_FILE")?.let(::File)?.takeIf { it.exists() }
    signingConfigs {
        if (keystore != null) {
            create("release") {
                storeFile = keystore
                storePassword = setting("SHAMBAPAY_KEYSTORE_PASSWORD")
                keyAlias = setting("SHAMBAPAY_KEY_ALIAS")
                keyPassword = setting("SHAMBAPAY_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // The production API address, so clerks do not have to type it.
            setting("SHAMBAPAY_API_URL")?.let { buildConfigField("String", "DEFAULT_API_URL", "\"$it\"") }
            if (keystore != null) signingConfig = signingConfigs.getByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

kotlin {
    jvmToolchain(17)
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons)
    debugImplementation(libs.compose.ui.tooling)
    implementation(libs.room.runtime)
    implementation(libs.room.ktx)
    ksp(libs.room.compiler)
    implementation(libs.work.runtime.ktx)
    implementation(libs.datastore.preferences)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp.logging)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.sentry.android)
    testImplementation(libs.junit)
}
