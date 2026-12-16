plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "app.tvcleaner.home"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.tvcleaner.home"
        minSdk = 28
        targetSdk = 34
        versionCode = 13
        versionName = "0.3.10"
    }

    // Clave de firma pública y compartida: así cada compilación se puede instalar encima de la anterior.
    // No da acceso a nada por sí misma (solo identifica el APK como "TV Cleaner Home").
    signingConfigs {
        create("shared") {
            storeFile = file("../signing/tvhome.jks")
            storePassword = "tvcleaner"
            keyAlias = "tvhome"
            keyPassword = "tvcleaner"
        }
    }

    buildTypes {
        debug {
            signingConfig = signingConfigs.getByName("shared")
        }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("shared")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
    }
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.10.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.animation:animation")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")
}
