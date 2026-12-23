plugins {
    alias(libs.plugins.android.application)
}

android {
    namespace = "np.edu.mrs.medrec"
    compileSdk = 36

    defaultConfig {
        applicationId = "np.edu.mrs.medrec"
        // ImageDecoder, used to convert HEIC photos, arrived in 28.
        minSdk = 28
        targetSdk = 36
        versionCode = 1
        versionName = "1.0.0"

        val baseUrl = providers.gradleProperty("mrsBaseUrl").get().trimEnd('/')
        buildConfigField("String", "MRS_BASE_URL", "\"$baseUrl\"")
    }

    buildFeatures {
        buildConfig = true
        viewBinding = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(libs.material)
    implementation(libs.androidx.activity)
    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.view)
    implementation(libs.androidx.lifecycle.livedata)
    implementation(libs.androidx.lifecycle.viewmodel)

    testImplementation(libs.junit)
    testImplementation(libs.androidx.core.testing)
    // The org.json in android.jar is a stub on the JVM.
    testImplementation(libs.json)
}
