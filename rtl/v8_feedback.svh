    // Inline inside the experimental top, immediately after calibration.
    // Register commits without conversions consume no plant interval in the bridge.
    wire predictor_tick = control_tick && !(commit_pending && !adc_valid);
    wire predictor_valid = active_enable && !active_shutdown && !fault && adc_valid &&
                           adc_code != 0 && adc_code != {ADC_WIDTH{1'b1}} &&
                           active_adc_gain > 0 && calibrated_temp < active_limit;
    wire signed [15:0] feedback_q6;
    delay_predictor #(.DELAY(V8_DELAY)) predictor (
        .clk(clk), .reset_n(reset_n), .tick(predictor_tick), .valid(predictor_valid),
        .measured(calibrated_temp), .prior_duty(duty_q8), .estimate(feedback_q6)
    );
`ifndef SYNTHESIS
    integer feedback_file;
    initial feedback_file = $fopen("v8_feedback.txt","w");
    always @(posedge clk)
        if (reset_n && control_tick && adc_valid)
            $fdisplay(feedback_file,"%0d",feedback_q6);
`endif
