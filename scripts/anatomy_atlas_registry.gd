extends RefCounted
class_name AnatomyAtlasRegistry

# A reference atlas may only be opened with the matching anatomical sex mode.
# Independent reference subjects remain separate; this does not imply that
# their geometry is merged into the base male/female body model.
const SEX_BY_ATLAS := {
	"base": "both",
	"z_anatomy_male": "male",
	"visible_human_male_bones": "male",
	"hra_v12_male": "male",
	"hubmap_hra_female": "female",
	"hra_v12_female": "female",
	"visible_human_female_bones": "female",
	"visible_human_female_lower_limb_muscles": "female",
	"hra_v15_female": "female"
}

static func is_compatible_with_mode(atlas_id: String, mode: String) -> bool:
	var required_sex := str(SEX_BY_ATLAS.get(atlas_id, "both"))
	return required_sex == "both" or required_sex == mode
