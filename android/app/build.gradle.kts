plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    useLibrary("android.test.runner")
    useLibrary("android.test.base")
    namespace = "dev.sofaremote"
    compileSdk = 35
    defaultConfig {
        applicationId = "dev.sofaremote"
        minSdk = 26
        targetSdk = 34
        versionCode = 11
        versionName = "0.9.0-internal"
        testInstrumentationRunner = "android.test.InstrumentationTestRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
}
