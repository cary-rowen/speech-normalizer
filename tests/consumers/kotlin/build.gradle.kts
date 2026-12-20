plugins { id("org.jetbrains.kotlin.jvm") }

java {
	sourceCompatibility = JavaVersion.VERSION_17
	targetCompatibility = JavaVersion.VERSION_17
}
kotlin.compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)

val normalizerVersion = providers.gradleProperty("normalizerVersion").orNull
	?.trim()
	?.takeIf { it.isNotEmpty() }
	?: file("../../../VERSION").takeIf { it.isFile }?.readText(Charsets.UTF_8)?.trim()?.takeIf { it.isNotEmpty() }
	?: throw GradleException("Set -PnormalizerVersion or provide the repository root VERSION file.")

dependencies {
	implementation("io.github.cary-rowen:speech-normalizer:$normalizerVersion")
	testImplementation("junit:junit:4.13.2")
}

sourceSets.test { resources.srcDir("../../shared") }

tasks.test {
	systemProperty("normalizer.version", normalizerVersion)
}
