plugins {
	id("org.jetbrains.kotlin.jvm")
	`maven-publish`
}
group = "io.github.cary-rowen"
version = providers.fileContents(layout.projectDirectory.file("../VERSION")).asText.get().trim()
java {
	sourceCompatibility = JavaVersion.VERSION_17
	targetCompatibility = JavaVersion.VERSION_17
	withSourcesJar()
}
kotlin.compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
dependencies { testImplementation("junit:junit:4.13.2") }
sourceSets.test { resources.srcDir("../tests/shared") }

tasks.withType<Jar>().configureEach {
	isPreserveFileTimestamps = false
	isReproducibleFileOrder = true
	from("../COPYING.txt") { into("META-INF") }
}
publishing {
	publications {
		create<MavenPublication>("library") {
			from(components["java"])
			artifactId = "speech-normalizer"
			pom {
				name.set("Speech Normalizer")
				description.set("Deterministic text normalization for speech engines")
				url.set("https://github.com/cary-rowen/speech-normalizer")
				licenses {
					license {
						name.set("GNU General Public License v2.0 or later")
						url.set("https://www.gnu.org/licenses/old-licenses/gpl-2.0.html")
					}
				}
				developers { developer { id.set("cary-rowen"); name.set("cary-rowen") } }
				scm {
					url.set("https://github.com/cary-rowen/speech-normalizer")
					connection.set("scm:git:https://github.com/cary-rowen/speech-normalizer.git")
				}
			}
		}
	}
	repositories {
		maven {
			name = "staging"
			url = layout.buildDirectory.dir("repository").get().asFile.toURI()
		}
	}
}
