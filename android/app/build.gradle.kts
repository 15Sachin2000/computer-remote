plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    useLibrary("android.test.runner")
    useLibrary("android.test.base")
    namespace = "dev.computerremote"
    compileSdk = 35
    defaultConfig {
        applicationId = "dev.computerremote"
        minSdk = 26
        targetSdk = 34
        versionCode = 12
        versionName = "0.9.1-internal"
        testInstrumentationRunner = "android.test.InstrumentationTestRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
}
