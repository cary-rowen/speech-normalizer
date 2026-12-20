pluginManagement {
	repositories { gradlePluginPortal(); mavenCentral() }
	plugins { id("org.jetbrains.kotlin.jvm") version "2.3.20" }
}

val repoUri = providers.gradleProperty("repositoryUrl").orNull
	?.trim()
	?.takeIf { it.isNotEmpty() }
	?.let { value ->
		if (value.startsWith("http://") || value.startsWith("https://") || value.startsWith("file:")) {
			java.net.URI.create(value)
		} else {
			val path = java.io.File(value)
			(if (path.isAbsolute) path else settingsDir.resolve(value)).canonicalFile.toURI()
		}
	}
	?: settingsDir.resolve("../../../kotlin/build/repository").canonicalFile.toURI()

dependencyResolutionManagement {
	repositoriesMode.set(org.gradle.api.initialization.resolve.RepositoriesMode.FAIL_ON_PROJECT_REPOS)
	repositories {
		mavenCentral {
			content { excludeGroup("io.github.cary-rowen") }
		}
		maven {
			url = repoUri
			content { includeGroup("io.github.cary-rowen") }
		}
	}
}

rootProject.name = "speech-normalizer-consumer"
