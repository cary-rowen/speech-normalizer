pluginManagement {
	repositories { gradlePluginPortal(); mavenCentral() }
	plugins { id("org.jetbrains.kotlin.jvm") version "2.3.20" }
}
dependencyResolutionManagement {
	repositories { mavenCentral() }
}
rootProject.name = "speech-normalizer"
