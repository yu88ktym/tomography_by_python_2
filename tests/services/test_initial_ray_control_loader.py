from seismic_tomography.services.initial_ray_control_loader import InitialRayControlLoader


def test_initial_ray_control_loader_normalizes_control_rows_to_domain_rules() -> None:
    rules = InitialRayControlLoader().load_from_rows(
        (
            {
                "name": " direct_main ",
                "template_kind": "DIRECT",
                "enabled": "true",
                "priority": 10,
                "required_phase": " p ",
            },
            {
                "template_kind": "layer_dive",
                "enabled": "false",
                "priority": 20,
                "max_source_depth": 50.0,
                "target_discontinuity_name": " moho ",
            },
            {
                "name": "via_conrad_rule",
                "template_kind": "layer_dive",
                "target_discontinuity_name": " conrad ",
                "required_discontinuity_name": "conrad",
            },
        )
    )

    assert len(rules) == 3
    assert rules[0].name == "direct_main"
    assert rules[0].template_kind == "direct"
    assert rules[0].enabled is True
    assert rules[0].priority == 10
    assert rules[0].required_phase == "P"

    assert rules[1].name == "control_rule_2"
    assert rules[1].template_kind == "layer_dive"
    assert rules[1].enabled is False
    assert rules[1].max_source_depth == 50.0
    assert rules[1].target_discontinuity_name == "moho"

    assert rules[2].template_kind == "layer_dive"
    assert rules[2].target_discontinuity_name == "conrad"
    assert rules[2].required_discontinuity_name == "conrad"
